from __future__ import annotations
import time
from typing import Any
from .config import REQUEST_TIMEOUT_MS

SUPPORTED_EXCHANGES = ("binance", "bybit", "okx", "kucoin", "lbank")
FUTURES_ADAPTERS = {"binance": "binanceusdm", "bybit": "bybit", "okx": "okx", "kucoin": "kucoinfutures"}
_MARKETS: dict[str, tuple[float, dict[str, Any]]] = {}


def normalize_symbol(symbol: str) -> str:
    value = symbol.strip().upper().replace("-", "/").replace("_", "/")
    if ":" in value or "/" in value:
        return value
    for quote in ("USDT", "USDC", "USD", "BTC", "ETH", "EUR"):
        if value.endswith(quote) and len(value) > len(quote):
            return f"{value[:-len(quote)]}/{quote}"
    return value


class MarketData:
    def client(self, exchange_id: str, market_type: str = "spot"):
        try:
            import ccxt.async_support as ccxt
        except ImportError as exc:
            raise RuntimeError("بسته ccxt نصب نیست؛ requirements.txt را نصب کنید") from exc
        exchange_id = exchange_id.lower().strip()
        if exchange_id not in SUPPORTED_EXCHANGES:
            raise ValueError(f"صرافی پشتیبانی نمی‌شود: {exchange_id}")
        if market_type not in ("spot", "future"):
            raise ValueError("market_type باید spot یا future باشد")
        adapter = FUTURES_ADAPTERS.get(exchange_id) if market_type == "future" else exchange_id
        if not adapter:
            raise ValueError(f"بازار فیوچرز {exchange_id} در این نسخه فعال نیست")
        cls = getattr(ccxt, adapter, None)
        if cls is None:
            raise ValueError(f"آداپتور {adapter} در نسخه CCXT موجود نیست")
        return cls({"enableRateLimit": True, "timeout": REQUEST_TIMEOUT_MS,
                    "options": {"defaultType": "swap" if market_type == "future" else "spot"}})

    async def load_markets(self, client):
        key = f"{client.id}:{client.options.get('defaultType')}"
        cached = _MARKETS.get(key)
        if cached and time.time() - cached[0] < 600:
            client.set_markets(cached[1])
        else:
            markets = await client.load_markets()
            _MARKETS[key] = (time.time(), markets)

    async def resolve(self, client, symbol: str, market_type: str):
        await self.load_markets(client)
        normalized = normalize_symbol(symbol)
        if market_type == "spot":
            if normalized not in client.markets:
                raise ValueError(f"نماد اسپات {normalized} پیدا نشد")
            return normalized
        base = normalized.split(":", 1)[0]
        candidates = [(s, m) for s, m in client.markets.items()
                      if m.get("swap") and m.get("active") is not False and s.split(":", 1)[0] == base]
        if not candidates:
            raise ValueError(f"قرارداد دائمی {base} پیدا نشد")
        quote = base.split("/")[-1]
        candidates.sort(key=lambda x: (not bool(x[1].get("linear")), x[1].get("settle") != quote))
        return candidates[0][0]

    @staticmethod
    def closed_candles(rows, timeframe_ms: int, now_ms: int | None = None):
        now_ms = int(time.time() * 1000) if now_ms is None else now_ms
        if rows and rows[-1][0] + timeframe_ms > now_ms:
            rows = rows[:-1]
        return rows

    async def candles(self, exchange: str, symbol: str, timeframe: str, limit: int, market_type: str):
        client = self.client(exchange, market_type)
        try:
            resolved = await self.resolve(client, symbol, market_type)
            rows = await client.fetch_ohlcv(resolved, timeframe=timeframe, limit=limit + 1)
            rows = self.closed_candles(rows, client.parse_timeframe(timeframe) * 1000)
            if len(rows) < 60:
                raise ValueError("داده کافی از صرافی دریافت نشد؛ حداقل ۶۰ کندل بسته لازم است")
            return rows[-limit:], resolved
        finally:
            await client.close()

    async def ticker(self, exchange: str, symbol: str, market_type: str):
        client = self.client(exchange, market_type)
        try:
            resolved = await self.resolve(client, symbol, market_type)
            t = await client.fetch_ticker(resolved)
            return {"exchange": exchange, "symbol": resolved, "market_type": market_type,
                    "last": t.get("last"), "bid": t.get("bid"), "ask": t.get("ask"),
                    "high_24h": t.get("high"), "low_24h": t.get("low"),
                    "base_volume": t.get("baseVolume"), "quote_volume": t.get("quoteVolume"),
                    "change_24h_pct": t.get("percentage"), "timestamp": t.get("timestamp"),
                    "source": "public_exchange_api"}
        finally:
            await client.close()

    async def derivatives(self, exchange: str, symbol: str):
        client = self.client(exchange, "future")
        try:
            resolved = await self.resolve(client, symbol, "future")
            result = {"exchange": exchange, "symbol": resolved, "source": "public_exchange_api",
                      "retrieved_at_ms": int(time.time() * 1000)}
            try:
                f = await client.fetch_funding_rate(resolved)
                result["funding_rate"] = f.get("fundingRate")
                result["funding_timestamp"] = f.get("timestamp")
            except Exception as e:
                result["funding_unavailable_reason"] = str(e)[:250]
            try:
                oi = await client.fetch_open_interest(resolved)
                result["open_interest"] = oi.get("openInterestAmount") or oi.get("openInterestValue") or oi.get("openInterest")
                result["open_interest_timestamp"] = oi.get("timestamp")
            except Exception as e:
                result["open_interest_unavailable_reason"] = str(e)[:250]
            return result
        finally:
            await client.close()

market_data = MarketData()
