from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, date, datetime

from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.macro import bls_release_utc, fomc_statement_utc
from app.jobs import sync_macro
from app.providers.base import MacroEvent, ProviderResponseError
from app.store.db import SessionFactory
from app.store.models import Event

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)


def fomc(d: date) -> MacroEvent:
    return MacroEvent(
        "FOMC", d, fomc_statement_utc(d), "US", "fed_fomc", {"kind": "fomc", "projections": True}
    )


def cpi(d: date) -> MacroEvent:
    return MacroEvent("CPI", d, bls_release_utc(d), "US", "fred_cpi", {"kind": "cpi"})


def nfp(d: date) -> MacroEvent:
    return MacroEvent("NFP", d, bls_release_utc(d), "US", "fred_nfp", {"kind": "nfp"})


class Listed:
    def __init__(self, *events: MacroEvent) -> None:
        self.events = list(events)
        self.calls: list[tuple[date, date]] = []

    async def get_macro_events(self, start: date, end: date) -> Sequence[MacroEvent]:
        self.calls.append((start, end))
        return self.events


class Broken:
    async def get_macro_events(self, start: date, end: date) -> Sequence[MacroEvent]:
        raise ProviderResponseError("fed", "no FOMC meetings found: has the page layout changed?")


async def stored(session: AsyncSession) -> list[tuple[str, date, str]]:
    rows = (
        await session.execute(
            select(Event).where(Event.type == "macro").order_by(Event.event_date, Event.source)
        )
    ).scalars()
    return [(e.payload["name"], e.event_date, e.source) for e in rows]


async def test_saves_every_source_and_two_on_one_day(
    session_factory: SessionFactory, session: AsyncSession, redis: Redis
) -> None:
    fed = Listed(fomc(date(2026, 12, 9)))
    fred = Listed(cpi(date(2026, 12, 4)), nfp(date(2026, 12, 4)))  # same day: both kept
    result = await sync_macro.run(session_factory, redis, [fed, fred], now=NOW)
    assert result.saved == {"fed_fomc": 1, "fred_cpi": 1, "fred_nfp": 1}
    assert fed.calls == [(date(2026, 10, 30), date(2028, 1, 3))]  # 30 days back, 400 ahead
    assert await stored(session) == [
        ("CPI", date(2026, 12, 4), "fred_cpi"),
        ("NFP", date(2026, 12, 4), "fred_nfp"),
        ("FOMC", date(2026, 12, 9), "fed_fomc"),
    ]
    row = (await session.execute(select(Event).where(Event.source == "fed_fomc"))).scalar_one()
    assert row.ticker is None
    assert row.event_time_utc == datetime(2026, 12, 9, 19, 0, tzinfo=UTC)
    assert row.payload == {"name": "FOMC", "country": "US", "kind": "fomc", "projections": True}


async def test_a_moved_date_replaces_the_old_one(
    session_factory: SessionFactory, session: AsyncSession, redis: Redis
) -> None:
    fred = Listed(cpi(date(2026, 12, 10)))
    await sync_macro.run(session_factory, redis, [fred], now=NOW)
    fred.events = [cpi(date(2026, 12, 11))]
    await sync_macro.run(session_factory, redis, [fred], now=NOW)
    assert await stored(session) == [("CPI", date(2026, 12, 11), "fred_cpi")]


async def test_a_failing_source_keeps_what_it_had(
    session_factory: SessionFactory, session: AsyncSession, redis: Redis
) -> None:
    await sync_macro.run(session_factory, redis, [Listed(fomc(date(2026, 12, 9)))], now=NOW)
    result = await sync_macro.run(
        session_factory, redis, [Broken(), Listed(cpi(date(2026, 12, 10)))], now=NOW
    )
    assert set(result.failed) == {"Broken"}
    assert await stored(session) == [
        ("FOMC", date(2026, 12, 9), "fed_fomc"),  # untouched
        ("CPI", date(2026, 12, 10), "fred_cpi"),
    ]
