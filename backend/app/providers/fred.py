"""FRED (St. Louis Fed): scheduled release dates of BLS reports.

`fred/release/dates` with include_release_dates_with_no_data=true lists upcoming dates too —
in practice only the next one or two (about a month ahead), so later months fill in as FRED
publishes them. Dates only; the 08:30 New York release time is BLS's (app.domain.macro).
bls.gov itself refuses scripted requests (HTTP 403), hence FRED.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Any

from app.domain.macro import bls_release_utc
from app.providers.base import MacroEvent, ProviderResponseError
from app.providers.http import ProviderHttp

BASE_URL = "https://api.stlouisfed.org/fred"

# FRED release id -> (name, kind, source)
RELEASES: dict[int, tuple[str, str, str]] = {
    10: ("CPI", "cpi", "fred_cpi"),  # Consumer Price Index
    50: ("NFP", "nfp", "fred_nfp"),  # Employment Situation (nonfarm payrolls)
}


def parse_release_dates(release_id: int, body: Any) -> list[date]:
    if not isinstance(body, dict) or not isinstance(body.get("release_dates"), list):
        message = body.get("error_message") if isinstance(body, dict) else None
        raise ProviderResponseError(
            "fred", f"release {release_id}: {message or 'unexpected shape'}"
        )
    out: set[date] = set()
    for row in body["release_dates"]:
        if not isinstance(row, dict) or row.get("release_id", release_id) != release_id:
            continue
        try:
            out.add(date.fromisoformat(str(row.get("date"))))
        except ValueError:
            continue
    return sorted(out)


class FredReleaseProvider:
    def __init__(self, http: ProviderHttp, api_key: str) -> None:
        self._http = http
        self._key = api_key

    async def get_macro_events(self, start: date, end: date) -> Sequence[MacroEvent]:
        events: list[MacroEvent] = []
        for release_id, (name, kind, source) in RELEASES.items():
            body = await self._http.get_json(
                f"{BASE_URL}/release/dates",
                params={
                    "release_id": str(release_id),
                    "realtime_start": start.isoformat(),
                    "include_release_dates_with_no_data": "true",
                    "sort_order": "asc",
                    "file_type": "json",
                    "api_key": self._key,
                },
            )
            events.extend(
                MacroEvent(
                    name=name,
                    event_date=d,
                    event_time_utc=bls_release_utc(d),
                    country="US",
                    source=source,
                    details={"kind": kind, "fred_release_id": release_id},
                )
                for d in parse_release_dates(release_id, body)
                if start <= d <= end
            )
        return events
