"""US macro events (FOMC, CPI, NFP) → `macro` events with no ticker (everyone sees them).

FOMC from the Federal Reserve's calendar page, CPI and jobs-report dates from FRED. Each source
re-derives its events from 30 days back to ~13 months ahead, so a moved date replaces the old
one. A source that fails, or returns nothing, leaves its stored events alone.

    uv run python -m app.jobs.sync_macro
"""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import structlog
from redis.asyncio import Redis

from app.config import get_settings
from app.domain.market import NEW_YORK
from app.jobs.lock import job_lock
from app.jobs.runtime import macro_providers, open_runtime
from app.jobs.stamps import run_job
from app.logs import configure_logging
from app.providers.base import MacroEvent, MacroProvider, ProviderError
from app.store.db import SessionFactory
from app.store.events import EventIn, replace_macro_events
from app.store.models import EventType

JOB = "sync_macro"
LOCK_TTL_S = 10 * 60
LOOK_BACK = timedelta(days=30)
LOOK_AHEAD = timedelta(days=400)

log = structlog.get_logger()


@dataclass
class MacroSyncResult:
    saved: dict[str, int] = field(default_factory=dict)  # source -> events written
    failed: dict[str, str] = field(default_factory=dict)  # provider -> error
    skipped: str | None = None


def _event(e: MacroEvent) -> EventIn:
    return EventIn(
        type=EventType.MACRO,
        ticker=None,
        event_date=e.event_date,
        event_time_utc=e.event_time_utc,
        source=e.source,
        payload={"name": e.name, "country": e.country, **e.details},
    )


async def run(
    session_factory: SessionFactory,
    redis: Redis,
    providers: Sequence[MacroProvider],
    *,
    now: datetime | None = None,
) -> MacroSyncResult:
    today = (now or datetime.now(UTC)).astimezone(NEW_YORK).date()
    start, end = today - LOOK_BACK, today + LOOK_AHEAD

    async with job_lock(redis, JOB, LOCK_TTL_S) as acquired:
        if not acquired:
            log.info("job.skipped", job=JOB, reason="already running")
            return MacroSyncResult(skipped="already running")

        result = MacroSyncResult()
        async with session_factory() as session:
            for provider in providers:
                name = type(provider).__name__
                try:
                    events = await provider.get_macro_events(start, end)
                except ProviderError as exc:
                    result.failed[name] = str(exc)
                    log.warning("macro.failed", job=JOB, provider=name, error=str(exc))
                    continue
                by_source: dict[str, list[EventIn]] = {}
                for e in events:
                    by_source.setdefault(e.source, []).append(_event(e))
                for source, rows in by_source.items():
                    result.saved[source] = await replace_macro_events(
                        session, source, start, end, rows
                    )
                await session.commit()

        log.info("job.done", job=JOB, saved=result.saved, failed=len(result.failed))
        return result


async def _main() -> None:
    configure_logging(get_settings().log_level)
    async with open_runtime() as rt:
        await run_job(JOB, lambda: run(rt.session_factory, rt.redis, macro_providers(rt)), rt.redis)


if __name__ == "__main__":
    asyncio.run(_main())
