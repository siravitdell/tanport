from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from app.domain.macro import bls_release_utc, fomc_statement_utc
from app.domain.market import BANGKOK


@pytest.mark.parametrize(
    ("last_day", "bangkok"),
    [
        # US winter (EST): 14:00 ET = 19:00 UTC = 02:00 the next day in Bangkok
        (date(2026, 12, 9), datetime(2026, 12, 10, 2, 0, tzinfo=BANGKOK)),
        (date(2027, 1, 27), datetime(2027, 1, 28, 2, 0, tzinfo=BANGKOK)),
        # US summer (EDT): an hour earlier in Bangkok
        (date(2026, 6, 17), datetime(2026, 6, 18, 1, 0, tzinfo=BANGKOK)),
        # the week US clocks change (8 Mar 2026): already summer time on 18 Mar
        (date(2026, 3, 18), datetime(2026, 3, 19, 1, 0, tzinfo=BANGKOK)),
    ],
)
def test_fomc_statement_time(last_day: date, bangkok: datetime) -> None:
    got = fomc_statement_utc(last_day)
    assert got.tzinfo == UTC
    assert got == bangkok


@pytest.mark.parametrize(
    ("day", "bangkok"),
    [
        (date(2026, 12, 10), datetime(2026, 12, 10, 20, 30, tzinfo=BANGKOK)),  # CPI, winter
        (date(2026, 12, 4), datetime(2026, 12, 4, 20, 30, tzinfo=BANGKOK)),  # NFP, winter
        (date(2027, 7, 2), datetime(2027, 7, 2, 19, 30, tzinfo=BANGKOK)),  # NFP, summer
    ],
)
def test_bls_release_time(day: date, bangkok: datetime) -> None:
    assert bls_release_utc(day) == bangkok
