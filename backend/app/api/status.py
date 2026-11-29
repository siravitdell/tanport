"""GET /api/status — when each job last worked, and how fresh each kind of data is.

Free-tier quotas are shared by every user (Alpha Vantage: 25 calls a day), so dividend data
can lag; the UI shows its age instead of hiding it.
"""

from __future__ import annotations

from datetime import UTC, date, datetime

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import func, select

from app.api.deps import CurrentUser, RedisDep, SessionDep
from app.jobs.stamps import LAST_ERROR_KEY, LAST_SUCCESS_KEY
from app.jobs.sync_dividends import LAST_SYNC_KEY
from app.store.holdings import list_holdings
from app.store.models import FxRate, News, Price
from app.worker import job_specs

router = APIRouter(prefix="/api/status", tags=["status"])
NEVER = datetime.min.replace(tzinfo=UTC)


class JobStatusOut(BaseModel):
    id: str
    last_success_utc: datetime | None
    last_error_utc: datetime | None  # only when newer than the last success
    last_error: str | None


class DividendSyncOut(BaseModel):
    ticker: str
    last_sync_utc: datetime | None  # None: never synced yet


class StatusOut(BaseModel):
    last_sync_utc: datetime | None  # the newest successful job run
    jobs: list[JobStatusOut]
    prices_latest_date: date | None
    fx_latest_date: date | None
    news_latest_utc: datetime | None
    dividends: list[DividendSyncOut]  # the user's holdings, oldest sync first


def _text(value: bytes | str) -> str:
    return value.decode() if isinstance(value, bytes) else value


def _parse(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


@router.get("")
async def get_status(user: CurrentUser, session: SessionDep, redis: RedisDep) -> StatusOut:
    # decode_responses=True gives str; normalize for the type checker either way
    successes = {_text(k): _text(v) for k, v in (await redis.hgetall(LAST_SUCCESS_KEY)).items()}
    errors = {_text(k): _text(v) for k, v in (await redis.hgetall(LAST_ERROR_KEY)).items()}

    jobs: list[JobStatusOut] = []
    for spec in job_specs("Asia/Bangkok"):
        ok = _parse(successes.get(spec.id))
        at_text, _, message = (errors.get(spec.id) or "").partition(" | ")
        failed = _parse(at_text)
        recent_failure = failed is not None and (ok is None or failed > ok)
        jobs.append(
            JobStatusOut(
                id=spec.id,
                last_success_utc=ok,
                last_error_utc=failed if recent_failure else None,
                last_error=message[:300] if recent_failure else None,
            )
        )

    tickers = [h.ticker for h in await list_holdings(session, user.id) if h.shares > 0]
    synced = {t: await redis.zscore(LAST_SYNC_KEY, t) for t in tickers}
    dividends = sorted(
        (
            DividendSyncOut(
                ticker=t,
                last_sync_utc=datetime.fromtimestamp(score, UTC) if score else None,
            )
            for t, score in synced.items()
        ),
        key=lambda d: (d.last_sync_utc is not None, d.last_sync_utc or NEVER, d.ticker),
    )

    stamps = [j.last_success_utc for j in jobs if j.last_success_utc]
    return StatusOut(
        last_sync_utc=max(stamps) if stamps else None,
        jobs=jobs,
        prices_latest_date=(
            await session.execute(select(func.max(Price.trade_date)))
        ).scalar_one_or_none(),
        fx_latest_date=(await session.execute(select(func.max(FxRate.date)))).scalar_one_or_none(),
        news_latest_utc=(
            await session.execute(select(func.max(News.published_at)))
        ).scalar_one_or_none(),
        dividends=dividends,
    )
