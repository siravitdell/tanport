"""Dividend income projection: "if I keep DCA-ing like this…".

Deliberately simple, and said so in the UI:
- each ticker's yield = dividends per share paid over the last 12 months ÷ its latest price
  (before US withholding); no price growth, no dividend growth, no reinvestment;
- current income per year = shares held now × that 12-month dividend × (1 − withholding) × USD/THB;
- new money: monthly DCA (THB) × 12 × years, split by the user's DCA percentages, each part
  earning its ticker's yield, net of withholding.

  projected net per year = current + monthly × 12 × years × net_yield_on_new_money

A ticker without a 12-month dividend history or a price counts as 0 % and is listed in
`unknown` (it may pay none, like AMZN, or not be synced yet).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal

HUNDRED = Decimal(100)
ZERO = Decimal(0)
MONTHS = 12


@dataclass(frozen=True, slots=True)
class TickerYield:
    ticker: str
    dividends_12m: Decimal | None  # USD per share paid in the last 12 months
    price: Decimal | None  # USD

    @property
    def gross_yield(self) -> Decimal | None:
        """0.0123 = 1.23 % a year, before withholding."""
        if self.dividends_12m is None or self.price is None or self.price <= 0:
            return None
        return self.dividends_12m / self.price


@dataclass(frozen=True, slots=True)
class ProjectionBase:
    current_net_thb: Decimal  # per year, from today's holdings
    current_value_thb: Decimal  # today's holdings at the latest prices
    net_yield_on_new_money: Decimal  # 0.0119 = each ฿100 invested adds ฿1.19 a year, net
    gross_yield_pct: Decimal  # the DCA mix's weighted yield, in %, before withholding
    unknown: tuple[str, ...]  # DCA or held tickers without a yield (counted as 0)


def projection_base(
    *,
    holdings: Mapping[str, Decimal],  # ticker -> shares held now
    dca_split: Mapping[str, Decimal],  # ticker -> percent (sums to 100)
    yields: Mapping[str, TickerYield],
    usd_thb: Decimal,
    withholding_rate: Decimal,
) -> ProjectionBase:
    keep = 1 - withholding_rate
    unknown: list[str] = []

    current_net = ZERO
    current_value = ZERO
    for ticker, shares in holdings.items():
        if shares <= 0:
            continue
        y = yields.get(ticker)
        if y is not None and y.price is not None:
            current_value += shares * y.price * usd_thb
        if y is not None and y.dividends_12m is not None:
            current_net += shares * y.dividends_12m * keep * usd_thb

    gross = ZERO
    for ticker, pct in dca_split.items():
        ticker_yield = yields.get(ticker)
        g = ticker_yield.gross_yield if ticker_yield is not None else None
        if g is None:
            unknown.append(ticker)
            continue
        gross += pct / HUNDRED * g

    return ProjectionBase(
        current_net_thb=current_net,
        current_value_thb=current_value,
        net_yield_on_new_money=gross * keep,
        gross_yield_pct=gross * HUNDRED,
        unknown=tuple(sorted(unknown)),
    )


def projected_net_per_year(base: ProjectionBase, monthly_dca_thb: Decimal, years: int) -> Decimal:
    invested = monthly_dca_thb * MONTHS * years
    return base.current_net_thb + invested * base.net_yield_on_new_money
