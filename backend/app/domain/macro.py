"""US macro events: when they happen.

- FOMC: the policy statement comes out at 2:00 p.m. New York time on the last day of the
  meeting (the press conference follows at 2:30). The event's date is that last day.
- CPI and the Employment Situation (nonfarm payrolls): BLS releases at 8:30 a.m. New York time
  (stated on every row of its release schedules).

Times are computed in America/New_York, so US daylight saving is right without hard-coding:
in Bangkok an FOMC statement is 02:00 (winter) / 01:00 (summer) the next morning, and CPI/NFP
20:30 / 19:30 the same evening.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time

from app.domain.market import NEW_YORK

FOMC_STATEMENT = time(14, 0)
BLS_RELEASE = time(8, 30)

MACRO_KINDS = {
    "fomc": "FOMC",
    "cpi": "CPI",
    "nfp": "NFP",
}


def new_york_time_utc(day: date, at: time) -> datetime:
    return datetime.combine(day, at, NEW_YORK).astimezone(UTC)


def fomc_statement_utc(last_day: date) -> datetime:
    return new_york_time_utc(last_day, FOMC_STATEMENT)


def bls_release_utc(day: date) -> datetime:
    return new_york_time_utc(day, BLS_RELEASE)
