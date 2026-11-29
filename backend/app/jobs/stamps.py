"""Record each job run's outcome in Redis (read by GET /api/status).

Used by the worker and by every `python -m app.jobs.<job>` run, so a job run by hand counts too.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any

import structlog
from redis.asyncio import Redis

LAST_SUCCESS_KEY = "jobs:last_success"  # hash: job id -> ISO time
LAST_ERROR_KEY = "jobs:last_error"  # hash: job id -> "ISO time | error"

log = structlog.get_logger()


async def run_job(job_id: str, fn: Callable[[], Awaitable[Any]], redis: Redis) -> None:
    """Run one job; log and record the outcome. Never lets an error escape (the scheduler, or
    the CLI, carries on); the error is logged with its traceback and stored."""
    started = datetime.now(UTC)
    structlog.contextvars.bind_contextvars(job=job_id)
    try:
        result = await fn()
    except Exception as exc:  # logged with traceback and recorded — not swallowed
        log.exception("job.error", error=f"{type(exc).__name__}: {exc}")
        await redis.hset(
            LAST_ERROR_KEY, job_id, f"{started.isoformat()} | {type(exc).__name__}: {exc}"
        )
    else:
        log.info("job.finished", result=repr(result)[:300])
        await redis.hset(LAST_SUCCESS_KEY, job_id, started.isoformat())
    finally:
        structlog.contextvars.unbind_contextvars("job")
