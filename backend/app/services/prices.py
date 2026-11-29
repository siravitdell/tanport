"""Latest known price per ticker: the live quote (Redis), else the last daily close."""

from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal

from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.store.prices import recent_prices
from app.store.quote_cache import load_quotes


async def latest_prices(
    session: AsyncSession, redis: Redis, tickers: Iterable[str]
) -> tuple[dict[str, Decimal], dict[str, str]]:
    """(price per ticker, where it came from: "quote" | "close"). Unknown tickers are absent."""
    wanted = list(dict.fromkeys(tickers))
    prices: dict[str, Decimal] = {}
    source: dict[str, str] = {}
    for ticker, quote in (await load_quotes(redis, wanted)).items():
        prices[ticker], source[ticker] = quote.price, "quote"
    for ticker in wanted:
        if ticker not in prices and (last := await recent_prices(session, ticker, 1)):
            prices[ticker], source[ticker] = last[-1].close, "close"
    return prices, source
