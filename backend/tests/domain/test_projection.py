from __future__ import annotations

from decimal import Decimal

import pytest

from app.domain.projection import (
    ProjectionBase,
    TickerYield,
    projected_net_per_year,
    projection_base,
)

D = Decimal
SPLIT = {"VOO": D(70), "QQQM": D(20), "SCHD": D(10)}
YIELDS = {
    "VOO": TickerYield("VOO", D("7.00"), D(500)),  # 1.4 %
    "QQQM": TickerYield("QQQM", D("1.20"), D(200)),  # 0.6 %
    "SCHD": TickerYield("SCHD", D("1.08"), D(30)),  # 3.6 %
    "AMZN": TickerYield("AMZN", None, D(250)),  # pays nothing
}


def base(**overrides: object) -> ProjectionBase:
    args: dict[str, object] = {
        "holdings": {"VOO": D(10), "AMZN": D(4)},
        "dca_split": SPLIT,
        "yields": YIELDS,
        "usd_thb": D(33),
        "withholding_rate": D("0.15"),
        **overrides,
    }
    return projection_base(**args)  # type: ignore[arg-type]


def test_current_income_and_value_from_holdings() -> None:
    b = base()
    assert b.current_net_thb == D("1963.5")  # 10 × 7.00 × 0.85 × 33; AMZN pays nothing
    assert b.current_value_thb == D(198000)  # (10 × 500 + 4 × 250) × 33


def test_weighted_yield_of_the_dca_mix() -> None:
    b = base()
    # 0.7 × 1.4 % + 0.2 × 0.6 % + 0.1 × 3.6 % = 1.46 % before tax
    assert b.gross_yield_pct == D("1.46")
    assert b.net_yield_on_new_money == D("0.01241")  # × 0.85
    assert b.unknown == ()


@pytest.mark.parametrize(
    ("monthly", "years", "expected"),
    [
        (D(0), 5, D("1963.5")),  # no DCA: today's income
        (D(6500), 1, D("1963.5") + D(78000) * D("0.01241")),
        (D(6500), 5, D("1963.5") + D(390000) * D("0.01241")),  # 1963.5 + 4839.9
        (D(6500), 10, D("1963.5") + D(780000) * D("0.01241")),
    ],
)
def test_projection_grows_with_money_put_in(
    monthly: Decimal, years: int, expected: Decimal
) -> None:
    assert projected_net_per_year(base(), monthly, years) == expected


def test_tickers_without_a_yield_count_as_zero_and_are_named() -> None:
    b = base(dca_split={"VOO": D(50), "AMZN": D(30), "NEW": D(20)})
    assert b.unknown == ("AMZN", "NEW")
    assert b.gross_yield_pct == D("0.70")  # only VOO's half earns


def test_30_percent_withholding_without_w8ben() -> None:
    assert base(withholding_rate=D("0.30")).net_yield_on_new_money == D("0.01022")  # 1.46 % × 0.70


def test_zero_price_is_not_a_division_error() -> None:
    assert TickerYield("X", D(1), D(0)).gross_yield is None
