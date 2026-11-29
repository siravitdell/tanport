from __future__ import annotations

import json
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
import respx

from app.providers.base import ProviderResponseError
from app.providers.fed import CALENDAR_URL, FedFomcProvider, parse_fomc_calendar
from app.providers.fred import BASE_URL, FredReleaseProvider, parse_release_dates
from app.providers.http import ProviderHttp

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
KEY = "fred-test-key-0000000000000000000"


def fomc_page() -> str:
    return (FIXTURES / "fed" / "fomccalendars.html").read_text(encoding="utf-8")


def fred(name: str) -> Any:
    return json.loads(
        (FIXTURES / "fred" / f"release_dates_{name}.json").read_text(encoding="utf-8")
    )


async def _noop_sleep(_: float) -> None:
    return None


def http(name: str) -> ProviderHttp:
    return ProviderHttp(name, httpx.AsyncClient(), sleep=_noop_sleep)


# --- Fed ---


def test_parses_the_recorded_fomc_calendar() -> None:
    meetings = parse_fomc_calendar(fomc_page())
    in_2026 = [(m.start, m.end, m.with_projections) for m in meetings if m.end.year == 2026]
    assert in_2026 == [
        (date(2026, 1, 27), date(2026, 1, 28), False),
        (date(2026, 3, 17), date(2026, 3, 18), True),
        (date(2026, 4, 28), date(2026, 4, 29), False),
        (date(2026, 6, 16), date(2026, 6, 17), True),
        (date(2026, 7, 28), date(2026, 7, 29), False),
        (date(2026, 9, 15), date(2026, 9, 16), True),
        (date(2026, 10, 27), date(2026, 10, 28), False),
        (date(2026, 12, 8), date(2026, 12, 9), True),
    ]
    assert len([m for m in meetings if m.end.year == 2027]) == 8
    # 2025 had a notation vote (22 Aug): not a meeting
    assert len([m for m in meetings if m.end.year == 2025]) == 8
    # across a month end: "Apr/May 30-1" (2024)
    assert any(m.start == date(2024, 4, 30) and m.end == date(2024, 5, 1) for m in meetings)


def test_a_page_without_meetings_is_an_error_not_an_empty_calendar() -> None:
    with pytest.raises(ProviderResponseError, match="layout"):
        parse_fomc_calendar("<html><body>Maintenance</body></html>")


@respx.mock
async def test_fed_provider_returns_statement_events_in_range() -> None:
    respx.get(CALENDAR_URL).mock(return_value=httpx.Response(200, text=fomc_page()))
    events = await FedFomcProvider(http("fed")).get_macro_events(
        date(2026, 11, 1), date(2027, 2, 28)
    )
    assert [(e.name, e.event_date) for e in events] == [
        ("FOMC", date(2026, 12, 9)),
        ("FOMC", date(2027, 1, 27)),
    ]
    december = events[0]
    assert december.event_time_utc == datetime(2026, 12, 9, 19, 0, tzinfo=UTC)  # 14:00 EST
    assert december.source == "fed_fomc"
    assert december.details == {"kind": "fomc", "meeting_start": "2026-12-08", "projections": True}


# --- FRED ---


def test_parses_recorded_release_dates() -> None:
    assert parse_release_dates(10, fred("cpi")) == [date(2026, 11, 10), date(2026, 12, 10)]
    assert parse_release_dates(50, fred("employment_situation")) == [
        date(2026, 11, 6),
        date(2026, 12, 4),
    ]


@pytest.mark.parametrize(
    "body",
    [
        {
            "error_code": 400,
            "error_message": "Bad Request.  The value for variable api_key is not registered.",
        },
        [],
        "x",
    ],
)
def test_release_dates_error_shapes(body: Any) -> None:
    with pytest.raises(ProviderResponseError):
        parse_release_dates(10, body)


def test_release_dates_skip_bad_rows() -> None:
    body = {
        "release_dates": [
            {"release_id": 10, "date": "2027-01-13"},
            {"release_id": 99, "date": "2027-01-01"},
            {"date": "nope"},
            "x",
        ]
    }
    assert parse_release_dates(10, body) == [date(2027, 1, 13)]


@respx.mock
async def test_fred_provider_asks_for_future_dates_of_cpi_and_nfp() -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        rid = request.url.params["release_id"]
        return httpx.Response(200, json=fred("cpi" if rid == "10" else "employment_situation"))

    route = respx.get(f"{BASE_URL}/release/dates").mock(side_effect=answer)
    events = await FredReleaseProvider(http("fred"), KEY).get_macro_events(
        date(2026, 11, 29), date(2027, 3, 1)
    )
    assert sorted((e.name, e.event_date) for e in events) == [
        ("CPI", date(2026, 12, 10)),
        ("NFP", date(2026, 12, 4)),
    ]
    cpi = next(e for e in events if e.name == "CPI")
    assert cpi.event_time_utc == datetime(2026, 12, 10, 13, 30, tzinfo=UTC)  # 08:30 EST
    assert cpi.source == "fred_cpi"
    params = route.calls[0].request.url.params
    assert params["include_release_dates_with_no_data"] == "true"
    assert params["realtime_start"] == "2026-11-29"
    assert params["file_type"] == "json"


@respx.mock
async def test_fred_errors_do_not_leak_the_key() -> None:
    respx.get(f"{BASE_URL}/release/dates").mock(
        return_value=httpx.Response(400, json={"error_message": f"bad key {KEY}"})
    )
    with pytest.raises(ProviderResponseError) as info:
        await FredReleaseProvider(http("fred"), KEY).get_macro_events(
            date(2026, 11, 29), date(2027, 3, 1)
        )
    assert KEY not in str(info.value)
