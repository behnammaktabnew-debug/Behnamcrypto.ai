from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import asyncio
from .config import APP_NAME, cors_origins
from .market import market_data, SUPPORTED_EXCHANGES
from .analysis import analyze, TIMEFRAMES
from .risk import calculate_risk
from .backtest import ema_backtest

app = FastAPI(title=APP_NAME, version="2.0.0", description="داده عمومی و تحلیل فقط خواندنی؛ بدون ثبت سفارش صرافی")
app.add_middleware(CORSMiddleware, allow_origins=cors_origins(), allow_credentials=False,
                   allow_methods=["GET", "POST"], allow_headers=["*"])

class RiskRequest(BaseModel):
    balance: float = Field(gt=0); risk_percent: float = Field(gt=0, le=5)
    entry: float = Field(gt=0); stop: float = Field(gt=0)
    leverage: float = Field(default=1, ge=1, le=125)
    direction: str = "long"; fee_rate: float = Field(default=.0005, ge=0, le=.02)
    target: float | None = Field(default=None, gt=0)

class BacktestRequest(BaseModel):
    exchange: str = "binance"; symbol: str = "BTC/USDT"; timeframe: str = "1h"
    market_type: str = "spot"; limit: int = Field(default=1000, ge=100, le=1000)
    fast_period: int = Field(default=20, ge=2, le=100); slow_period: int = Field(default=50, ge=3, le=200)
    initial_balance: float = Field(default=1000, gt=0); fee_rate: float = Field(default=.0005, ge=0, le=.02)
    slippage_rate: float = Field(default=.0002, ge=0, le=.02)


def validate(exchange, market_type, timeframe=None):
    if exchange.lower() not in SUPPORTED_EXCHANGES: raise HTTPException(400, "صرافی پشتیبانی نمی‌شود")
    if market_type not in ("spot", "future"): raise HTTPException(400, "market_type باید spot یا future باشد")
    if timeframe and timeframe not in TIMEFRAMES: raise HTTPException(400, "تایم‌فریم پشتیبانی نمی‌شود")

@app.get("/health")
async def health():
    return {"status":"ok","service":APP_NAME,"version":"2.0.0","mode":"read_only",
            "supported_exchanges":SUPPORTED_EXCHANGES,"order_placement":False}

@app.get("/v1/exchanges")
async def exchanges():
    return {"items":[{"id":x,"spot":True,"futures":x in ("binance","bybit","okx","kucoin"),"private_trading":False} for x in SUPPORTED_EXCHANGES]}

@app.get("/v1/ticker")
async def ticker(exchange:str="binance",symbol:str="BTC/USDT",market_type:str="spot"):
    validate(exchange,market_type)
    try: return await market_data.ticker(exchange.lower(),symbol,market_type)
    except ValueError as e: raise HTTPException(400,str(e))
    except Exception as e: raise HTTPException(502,f"خطای دریافت تیکر: {str(e)[:300]}")

@app.get("/v1/analyze")
async def analyze_endpoint(exchange:str="binance",symbol:str="BTC/USDT",timeframe:str="4h",market_type:str="spot",limit:int=Query(240,ge=60,le=1000)):
    validate(exchange,market_type,timeframe)
    try:
        rows,resolved=await market_data.candles(exchange.lower(),symbol,timeframe,limit,market_type)
        return analyze(rows,exchange.lower(),resolved,timeframe,market_type)
    except ValueError as e: raise HTTPException(400,str(e))
    except Exception as e: raise HTTPException(502,f"خطای تحلیل/دریافت داده: {str(e)[:300]}")

@app.get("/v1/analyze/multi")
async def multi(exchange:str="binance",symbol:str="BTC/USDT",market_type:str="spot",limit:int=240):
    validate(exchange,market_type)
    if not 60<=limit<=1000: raise HTTPException(400,"limit باید بین ۶۰ و ۱۰۰۰ باشد")
    try:
        tfs=("4h","1h","15m")
        results=await asyncio.gather(*(market_data.candles(exchange.lower(),symbol,tf,limit,market_type) for tf in tfs))
        analyses={tf:analyze(rows,exchange.lower(),resolved,tf,market_type) for tf,(rows,resolved) in zip(tfs,results)}
        trends={tf:a["trend"] for tf,a in analyses.items()}
        direction="long" if trends["4h"]=="bullish" and trends["1h"]=="bullish" else "short" if trends["4h"]=="bearish" and trends["1h"]=="bearish" else "wait"
        return {"symbol":symbol.upper(),"exchange":exchange,"market_type":market_type,"timeframes":analyses,
                "alignment":trends,"decision":direction,"notice":"همگرایی تایم‌فریم احتمال برد نیست و به‌تنهایی سیگنال ورود محسوب نمی‌شود."}
    except ValueError as e: raise HTTPException(400,str(e))
    except Exception as e: raise HTTPException(502,f"خطای تحلیل چندتایم‌فریمی: {str(e)[:300]}")

@app.get("/v1/derivatives/metrics")
async def derivatives(exchange:str="binance",symbol:str="BTC/USDT"):
    validate(exchange,"future")
    try: return await market_data.derivatives(exchange.lower(),symbol)
    except ValueError as e: raise HTTPException(400,str(e))
    except Exception as e: raise HTTPException(502,f"داده مشتقات در دسترس نیست: {str(e)[:250]}")

@app.post("/v1/risk/calculate")
async def risk(payload:RiskRequest):
    try: return calculate_risk(**payload.model_dump())
    except ValueError as e: raise HTTPException(400,str(e))

@app.post("/v1/backtest/ema")
async def backtest(payload:BacktestRequest):
    validate(payload.exchange,payload.market_type,payload.timeframe)
    if payload.fast_period>=payload.slow_period: raise HTTPException(400,"دوره سریع باید کوچک‌تر از دوره کند باشد")
    try:
        rows,resolved=await market_data.candles(payload.exchange.lower(),payload.symbol,payload.timeframe,payload.limit,payload.market_type)
        out=ema_backtest(rows,payload.fast_period,payload.slow_period,payload.initial_balance,payload.fee_rate,payload.slippage_rate)
        out.update({"exchange":payload.exchange,"symbol":resolved,"timeframe":payload.timeframe,"market_type":payload.market_type})
        return out
    except ValueError as e: raise HTTPException(400,str(e))
    except Exception as e: raise HTTPException(502,f"خطای بک‌تست: {str(e)[:250]}")
