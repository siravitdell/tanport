from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from fastapi import FastAPI
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_now
from app.domain.prices import PriceRow
from app.providers.base import FxRate
from app.store import fx as fx_store
from app.store.events import EventIn, upsert_events
from app.store.models import EventType
from app.store.prices import upsert_prices
from tests.api.conftest import buy

D = Decimal
NOW = datetime(2026, 11, 24, 12, 0, tzinfo=UTC)


@pytest.fixture(autouse=True)
def pin_clock(app: FastAPI) -> None:
    app.dependency_overrides[get_now] = lambda: NOW


def pay(ticker: str, d: date, dps: str, *, estimate: bool = False) -> EventIn:
    return EventIn(
        type=EventType.DIVIDEND_PAY,
        ticker=ticker,
        event_date=d,
        source="estimate" if estimate else "alphavantage",
        is_estimate=estimate,
        payload={"dps": dps},
    )


@pytest.fixture
async def market(session: AsyncSession) -> None:
    await fx_store.upsert_rates(session, [FxRate(date(2026, 11, 24), "USD/THB", D(33))], "bot")
    close = date(2026, 11, 23)
    await upsert_prices(
        session,
        [
            PriceRow("VOO", close, None, None, None, D(500), None),
            PriceRow("QQQM", close, None, None, None, D(200), None),
            PriceRow("SCHD", close, None, None, None, D(30), None),
        ],
        "tiingo",
    )
    await upsert_events(
        session,
        [
            # VOO: four quarters in the last 12 months = $7.00 (1.4 %)
            *[
                pay("VOO", d, "1.75")
                for d in (
                    date(2025, 12, 30),
                    date(2026, 3, 31),
                    date(2026, 6, 30),
                    date(2026, 9, 30),
                )
            ],
            pay("VOO", date(2025, 9, 30), "9.99"),  # more than 12 months ago
            pay("VOO", date(2026, 12, 31), "1.80", estimate=True),  # not paid yet
            pay("QQQM", date(2026, 6, 30), "1.20"),  # 0.6 %
            # SCHD: a price but no dividends synced -> unknown
        ],
    )


@pytest.mark.usefixtures("market")
async def test_projection_from_trailing_dividends(alice: AsyncClient) -> None:
    await buy(alice, "VOO", "10", day="2025-01-02")
    resp = await alice.get("/api/income/projection", params={"monthly_dca_thb": "6500", "years": 5})
    assert resp.status_code == 200, resp.text
    body = resp.json()

    assert body["dca_split"] == {"VOO": "70", "QQQM": "20", "SCHD": "10"}  # the default
    assert body["current_net_thb"] == "1963.5"  # 10 × 7.00 × 0.85 × 33
    assert body["current_value_thb"] == "165000"  # 10 × 500 × 33
    # 0.7 × 1.4 % + 0.2 × 0.6 % (+ SCHD unknown = 0)
    assert body["gross_yield_pct"] == "1.1"
    assert body["unknown"] == ["SCHD"]
    voo = next(t for t in body["tickers"] if t["ticker"] == "VOO")
    assert (voo["dividends_12m"], voo["gross_yield_pct"]) == ("7", "1.4")

    p = body["projected"]
    assert (p["invested_thb"], p["years"]) == ("390000", 5)
    # 1963.5 + 390000 × 0.011 × 0.85
    assert p["net_per_year_thb"] == "5610"
    assert p["net_per_month_thb"] == "467.5"


@pytest.mark.usefixtures("market")
async def test_projection_without_parameters_returns_the_parts(alice: AsyncClient) -> None:
    body = (await alice.get("/api/income/projection")).json()
    assert body["projected"] is None
    assert body["current_net_thb"] == "0"  # holds nothing yet
    assert body["net_yield_on_new_money"] == "0.00935"  # 1.1 % × 0.85


async def test_projection_needs_a_rate(alice: AsyncClient) -> None:
    assert (await alice.get("/api/income/projection")).status_code == 503


@pytest.mark.parametrize(
    "params", [{"monthly_dca_thb": "-1", "years": 5}, {"monthly_dca_thb": "100", "years": 99}]
)
async def test_projection_validation(alice: AsyncClient, params: dict[str, str | int]) -> None:
    assert (await alice.get("/api/income/projection", params=params)).status_code == 422
