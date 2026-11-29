"""Shared resources for jobs (worker and one-off CLI runs): DB, Redis, HTTP, providers."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

import httpx
import structlog
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.config import Settings, get_settings
from app.providers.alphavantage import AlphaVantageDividendProvider
from app.providers.base import MacroProvider, ProviderError
from app.providers.bot_fx import BotFxProvider
from app.providers.fed import FedFomcProvider
from app.providers.finnhub import (
    FinnhubEarningsProvider,
    FinnhubNewsProvider,
    FinnhubQuoteProvider,
)
from app.providers.fred import FredReleaseProvider
from app.providers.http import ProviderHttp
from app.providers.tiingo import TiingoPriceProvider
from app.ratelimit import provider_limiter
from app.redis_client import make_redis
from app.store.db import make_engine, make_session_factory

HTTP_TIMEOUT = httpx.Timeout(30.0, connect=10.0)


class ProviderNotConfiguredError(ProviderError):
    """The API key/token for a provider is missing from the environment."""


@dataclass(frozen=True)
class Runtime:
    config: Settings
    session_factory: async_sessionmaker[AsyncSession]
    redis: Redis
    http: httpx.AsyncClient

    def fed_fomc(self) -> FedFomcProvider:
        return FedFomcProvider(ProviderHttp("fed", self.http, provider_limiter(self.redis, "fed")))

    def fred_releases(self) -> FredReleaseProvider:
        key = self.config.fred_api_key.get_secret_value()
        if not key:
            raise ProviderNotConfiguredError("fred", "FRED_API_KEY is not set")
        http = ProviderHttp("fred", self.http, provider_limiter(self.redis, "fred"))
        return FredReleaseProvider(http, key)

    def bot_fx(self) -> BotFxProvider:
        token = self.config.bot_api_token.get_secret_value()
        if not token:
            raise ProviderNotConfiguredError("bot", "BOT_API_TOKEN is not set")
        http = ProviderHttp("bot", self.http, provider_limiter(self.redis, "bot"))
        return BotFxProvider(http, token)

    def finnhub_quotes(self) -> FinnhubQuoteProvider:
        token = self.config.finnhub_api_key.get_secret_value()
        if not token:
            raise ProviderNotConfiguredError("finnhub", "FINNHUB_API_KEY is not set")
        http = ProviderHttp("finnhub", self.http, provider_limiter(self.redis, "finnhub"))
        return FinnhubQuoteProvider(http, token)

    def finnhub_earnings(self) -> FinnhubEarningsProvider:
        token = self.config.finnhub_api_key.get_secret_value()
        if not token:
            raise ProviderNotConfiguredError("finnhub", "FINNHUB_API_KEY is not set")
        # same 60/min budget as the quotes (one shared limiter)
        http = ProviderHttp("finnhub", self.http, provider_limiter(self.redis, "finnhub"))
        return FinnhubEarningsProvider(http, token)

    def finnhub_news(self) -> FinnhubNewsProvider:
        token = self.config.finnhub_api_key.get_secret_value()
        if not token:
            raise ProviderNotConfiguredError("finnhub", "FINNHUB_API_KEY is not set")
        http = ProviderHttp("finnhub", self.http, provider_limiter(self.redis, "finnhub"))
        return FinnhubNewsProvider(http, token)

    def tiingo_prices(self) -> TiingoPriceProvider:
        token = self.config.tiingo_api_key.get_secret_value()
        if not token:
            raise ProviderNotConfiguredError("tiingo", "TIINGO_API_KEY is not set")
        # Hourly limit: waiting a few minutes for a slot is fine for a nightly job.
        # Daily limit: don't wait (a whole day) — fail and let the next run catch up.
        http = ProviderHttp(
            "tiingo",
            self.http,
            provider_limiter(self.redis, "tiingo_daily"),
            limiter_max_wait_s=0,
            extra_limits=[(provider_limiter(self.redis, "tiingo"), 300)],
        )
        return TiingoPriceProvider(http, token)

    def alphavantage_dividends(self) -> AlphaVantageDividendProvider:
        key = self.config.alphavantage_api_key.get_secret_value()
        if not key:
            raise ProviderNotConfiguredError("alphavantage", "ALPHAVANTAGE_API_KEY is not set")
        # 1 request/second: wait for it. 25/day: never wait — the job defers the rest instead.
        http = ProviderHttp(
            "alphavantage",
            self.http,
            provider_limiter(self.redis, "alphavantage"),
            limiter_max_wait_s=0,
            extra_limits=[(provider_limiter(self.redis, "alphavantage_burst"), 10)],
        )
        return AlphaVantageDividendProvider(http, key)


def macro_providers(rt: Runtime) -> list[MacroProvider]:
    """FOMC always; CPI/NFP when FRED_API_KEY is set (otherwise logged and skipped)."""
    providers: list[MacroProvider] = [rt.fed_fomc()]
    try:
        providers.append(rt.fred_releases())
    except ProviderNotConfiguredError as exc:
        structlog.get_logger().warning("macro.fred_not_configured", error=str(exc))
    return providers


@asynccontextmanager
async def open_runtime(config: Settings | None = None) -> AsyncIterator[Runtime]:
    config = config or get_settings()
    engine = make_engine(config.database_url)
    redis = make_redis(config.redis_url)
    async with httpx.AsyncClient(timeout=HTTP_TIMEOUT) as http:
        try:
            yield Runtime(
                config=config,
                session_factory=make_session_factory(engine),
                redis=redis,
                http=http,
            )
        finally:
            await redis.aclose()
            await engine.dispose()
