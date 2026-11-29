"""Federal Reserve: FOMC meeting dates from the official calendar page (no API exists).

https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm — one panel per year
("2026 FOMC Meetings"), one row per meeting: month ("March", or "Apr/May" across a month end)
and days ("17-18", "17-18*" with a Summary of Economic Projections, "30-1"). Notation votes and
unscheduled meetings are skipped. Parsed with the standard library only; if the page's layout
changes and nothing parses, that is an error, never "no meetings".
"""

from __future__ import annotations

import html
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from app.domain.macro import fomc_statement_utc
from app.providers.base import MacroEvent, ProviderResponseError
from app.providers.http import ProviderHttp

CALENDAR_URL = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
SOURCE = "fed_fomc"

_MONTHS = {
    m: i + 1
    for i, m in enumerate(
        (
            "jan", "feb", "mar", "apr", "may", "jun",
            "jul", "aug", "sep", "oct", "nov", "dec",
        )
    )
}  # fmt: skip
_PANEL = re.compile(
    r'<div class="panel panel-default">(.*?)(?=<div class="panel panel-default">|\Z)', re.S
)
_YEAR = re.compile(r">\s*(\d{4}) FOMC Meetings\s*<")
_ROW = re.compile(
    r'fomc-meeting__month[^"]*"[^>]*>\s*<strong>([^<]+)</strong>.*?fomc-meeting__date[^"]*"[^>]*>([^<]+)<',
    re.S,
)
_DAYS = re.compile(r"^(\d{1,2})-(\d{1,2})(\*?)$")


@dataclass(frozen=True, slots=True)
class FomcMeeting:
    start: date
    end: date  # the statement day
    with_projections: bool  # Summary of Economic Projections ("*")


def _month(name: str) -> int | None:
    return _MONTHS.get(name.strip()[:3].lower())


def parse_fomc_calendar(page: str) -> list[FomcMeeting]:
    meetings: list[FomcMeeting] = []
    for panel in _PANEL.findall(page):
        year_match = _YEAR.search(panel)
        if not year_match:
            continue
        year = int(year_match.group(1))
        for month_text, days_text in _ROW.findall(panel):
            days = _DAYS.match(html.unescape(days_text).strip())
            if not days:
                continue  # "22 (notation vote)", "(unscheduled)", ...
            first, last, star = int(days.group(1)), int(days.group(2)), days.group(3)
            months = [m for m in (_month(p) for p in month_text.split("/")) if m]
            if not months:
                continue
            start_month, end_month = months[0], months[-1]
            try:
                start = date(year, start_month, first)
                end = date(year + (1 if end_month < start_month else 0), end_month, last)
            except ValueError:
                continue
            meetings.append(FomcMeeting(start, end, bool(star)))
    if not meetings:
        raise ProviderResponseError("fed", "no FOMC meetings found: has the page layout changed?")
    return sorted(meetings, key=lambda m: m.end)


class FedFomcProvider:
    def __init__(self, http: ProviderHttp) -> None:
        self._http = http

    async def get_macro_events(self, start: date, end: date) -> Sequence[MacroEvent]:
        page = await self._http.get_text(CALENDAR_URL)
        return [
            MacroEvent(
                name="FOMC",
                event_date=m.end,
                event_time_utc=fomc_statement_utc(m.end),
                country="US",
                source=SOURCE,
                details={
                    "kind": "fomc",
                    "meeting_start": m.start.isoformat(),
                    "projections": m.with_projections,
                },
            )
            for m in parse_fomc_calendar(page)
            if start <= m.end <= end
        ]
