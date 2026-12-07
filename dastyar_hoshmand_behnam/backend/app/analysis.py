from __future__ import annotations
from datetime import datetime, timezone
import numpy as np
import pandas as pd

TIMEFRAMES = {"1m", "3m", "5m", "15m", "30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d", "1w"}


def _n(value):
    return None if pd.isna(value) else float(value)


def analyze(rows, exchange, symbol, timeframe, market_type):
    if len(rows) < 60:
        raise ValueError("حداقل ۶۰ کندل بسته‌شده لازم است")
    df = pd.DataFrame(rows, columns=["time", "open", "high", "low", "close", "volume"])
    c, h, l, v = df.close, df.high, df.low, df.volume
    for p in (9, 20, 21, 50, 100, 200):
        df[f"ema{p}"] = c.ewm(span=p, adjust=False).mean()
        df[f"sma{p}"] = c.rolling(p).mean()
    delta = c.diff(); gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    df["rsi14"] = (100 - 100/(1+rs)).mask((loss == 0) & (gain > 0), 100).mask((gain == 0) & (loss > 0), 0).mask((gain == 0) & (loss == 0), 50)
    tr = pd.concat([h-l, (h-c.shift()).abs(), (l-c.shift()).abs()], axis=1).max(axis=1)
    df["atr14"] = tr.rolling(14).mean()
    fast, slow = c.ewm(span=12, adjust=False).mean(), c.ewm(span=26, adjust=False).mean()
    df["macd"] = fast-slow; df["macd_signal"] = df.macd.ewm(span=9, adjust=False).mean()
    df["macd_hist"] = df.macd-df.macd_signal
    mid, std = c.rolling(20).mean(), c.rolling(20).std()
    df["bb_upper"], df["bb_lower"] = mid+2*std, mid-2*std
    tp = (h+l+c)/3; mf = tp*v
    pos = mf.where(tp > tp.shift(), 0).rolling(14).sum(); neg = mf.where(tp < tp.shift(), 0).rolling(14).sum()
    df["mfi14"] = (100-100/(1+pos/neg.replace(0, np.nan))).fillna(50)
    df["obv"] = (np.sign(c.diff()).fillna(0)*v).cumsum()
    up, down = h.diff(), -l.diff(); plus = up.where((up > down)&(up > 0), 0); minus = down.where((down > up)&(down > 0), 0)
    atr_w = tr.ewm(alpha=1/14, adjust=False).mean()
    pdi = 100*plus.ewm(alpha=1/14, adjust=False).mean()/atr_w.replace(0, np.nan)
    mdi = 100*minus.ewm(alpha=1/14, adjust=False).mean()/atr_w.replace(0, np.nan)
    dx = 100*(pdi-mdi).abs()/(pdi+mdi).replace(0, np.nan); df["adx14"] = dx.ewm(alpha=1/14, adjust=False).mean()
    last = df.iloc[-1]; price = float(last.close); rsi = _n(last.rsi14); atr = _n(last.atr14)
    trend = "bullish" if last.ema20 > last.ema50 and price > last.ema20 else "bearish" if last.ema20 < last.ema50 and price < last.ema20 else "neutral"
    macd_bull = bool(last.macd > last.macd_signal); ema_bull = bool(last.ema9 > last.ema21 > last.ema50)
    adx = _n(last.adx14)
    long_score = sum([trend == "bullish", ema_bull, macd_bull, rsi is not None and 50 < rsi < 70, adx is not None and adx > 20])
    short_score = sum([trend == "bearish", not ema_bull, not macd_bull, rsi is not None and 30 < rsi < 50, adx is not None and adx > 20])
    signal = "no_trade"
    if long_score >= 4 and long_score > short_score: signal = "long_watch"
    elif short_score >= 4 and short_score > long_score: signal = "short_watch"
    stop, targets = None, []
    if atr and signal == "long_watch": stop = price-1.5*atr; targets = [price+3*atr, price+4.5*atr]
    elif atr and signal == "short_watch": stop = price+1.5*atr; targets = [price-3*atr, price-4.5*atr]
    return {"symbol": symbol.upper(), "resolved_symbol": symbol, "exchange": exchange, "market_type": market_type,
            "timeframe": timeframe, "price": price, "as_of": datetime.fromtimestamp(rows[-1][0]/1000, tz=timezone.utc).isoformat(),
            "as_of_ms": int(rows[-1][0]), "trend": trend, "signal": signal,
            "confluence": {"long": long_score, "short": short_score, "max": 5, "is_win_probability": False},
            "indicators": {k: _n(last[k]) for k in ["ema9","ema20","ema21","ema50","ema100","ema200","sma20","sma50","rsi14","macd","macd_signal","macd_hist","atr14","adx14","mfi14","obv","bb_upper","bb_lower"]},
            "support_50": float(df.low.tail(50).min()), "resistance_50": float(df.high.tail(50).max()),
            "stop_reference": stop, "targets": targets,
            "notice": "امتیاز، همگرایی قواعد است و احتمال برد نیست. این خروجی توصیه مالی یا تضمین سود نیست.",
            "data_source": "public_exchange_ohlcv"}
