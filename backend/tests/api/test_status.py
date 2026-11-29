from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

from httpx import AsyncClient
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.prices import PriceRow
from app.jobs.stamps import LAST_ERROR_KEY, LAST_SUCCESS_KEY
from app.jobs.sync_dividends import LAST_SYNC_KEY
from app.providers.base import FxRate
from app.store import fx as fx_store
from app.store.prices import upsert_prices
from tests.api.conftest import buy


async def test_status_reports_jobs_and_data_age(
    alice: AsyncClient, session: AsyncSession, redis: Redis
) -> None:
    await buy(alice, "VOO", "1")
    await buy(alice, "KO", "1")
    await redis.hset(
        LAST_SUCCESS_KEY,
        mapping={
            "sync_quotes": "2026-11-29T04:20:00+00:00",
            "sync_fx": "2026-11-28T11:30:00+00:00",
            "sync_dividends": "2026-11-27T23:00:00+00:00",
        },
    )
    await redis.hset(
        LAST_ERROR_KEY,
        mapping={
            # newer than the last success: shown
            "sync_dividends": "2026-11-28T23:00:00+00:00 | ProviderRateLimitedError: daily quota",
            "sync_fx": "2026-11-20T11:30:00+00:00 | ProviderUnavailableError: old",  # fixed since
        },
    )
    await redis.zadd(LAST_SYNC_KEY, {"VOO": datetime(2026, 11, 27, tzinfo=UTC).timestamp()})
    await upsert_prices(
        session,
        [PriceRow("VOO", date(2026, 11, 27), None, None, None, Decimal(660), None)],
        "tiingo",
    )
    await fx_store.upsert_rates(
        session, [FxRate(date(2026, 11, 27), "USD/THB", Decimal(34))], "bot"
    )

    body = (await alice.get("/api/status")).json()
    assert body["last_sync_utc"] == "2026-11-29T04:20:00Z"
    jobs = {j["id"]: j for j in body["jobs"]}
    assert "sync_macro" in jobs
    assert "sync_news" in jobs
    assert jobs["sync_dividends"]["last_error"] == "ProviderRateLimitedError: daily quota"
    assert jobs["sync_fx"]["last_error"] is None  # an older error than the last success
    assert jobs["sync_earnings"] == {
        "id": "sync_earnings",
        "last_success_utc": None,
        "last_error_utc": None,
        "last_error": None,
    }
    assert (body["prices_latest_date"], body["fx_latest_date"]) == ("2026-11-27", "2026-11-27")
    # never-synced first, then oldest
    assert [(d["ticker"], d["last_sync_utc"]) for d in body["dividends"]] == [
        ("KO", None),
        ("VOO", "2026-11-27T00:00:00Z"),
    ]


async def test_status_requires_login(client: AsyncClient) -> None:
    assert (await client.get("/api/status")).status_code == 401
