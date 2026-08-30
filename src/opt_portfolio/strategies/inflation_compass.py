"""David Varadi's Inflation Compass regime strategy."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Dict, Optional, Tuple

import numpy as np
import pandas as pd

from ..config import BACKTEST
from ..core.cache import DataCache, get_cache


INFLATION_COMPASS_TICKERS = (
    "SPY", "XLE", "XLK", "XLU", "XLP", "IEF", "XLI", "XLF", "XLB", "XLV"
)
POSITIVE_BASKET = {"XLE": 0.5, "XLI": 1 / 6, "XLF": 1 / 6, "XLB": 1 / 6}
NEGATIVE_BASKET = {"XLU": 1 / 3, "XLV": 1 / 3, "XLP": 1 / 3}
REGIME_ALLOCATIONS = {
    (True, True): {"XLE": 1.0},
    (True, False): {"XLK": 1.0},
    (False, True): {"XLU": 1.0},
    (False, False): {"XLP": 0.5, "IEF": 0.5},
}
RETIREMENT_PENSION_STRATEGY_NAME = "Inflation Compass (퇴직연금)"
RETIREMENT_PENSION_BENCHMARK_NAME = "KODEX 미국S&P500 70/30"
RETIREMENT_PENSION_LONG_TERM_STRATEGY_NAME = "Inflation Compass (퇴직연금 장기 검증)"
RETIREMENT_PENSION_LONG_TERM_BENCHMARK_NAME = "SPY / IEF 70/30"
RETIREMENT_PENSION_BENCHMARK_ETF = {
    "ticker": "379800.KS",
    "code": "379800",
    "name": "KODEX 미국S&P500",
}
# Retirement-pension proxies. Keys are yfinance-compatible KRX symbols.
RETIREMENT_PENSION_ETFS = {
    "XLK": {"ticker": "463680.KS", "code": "463680", "name": "KODEX 미국S&P500테크놀로지"},
    "XLU": {"ticker": "463640.KS", "code": "463640", "name": "KODEX 미국S&P500유틸리티"},
    "XLE": {"ticker": "218420.KS", "code": "218420", "name": "KODEX 미국S&P500에너지(합성)"},
    "XLP": {"ticker": "453630.KS", "code": "453630", "name": "KODEX 미국S&P500필수소비재"},
    "IEF": {"ticker": "0091C0.KS", "code": "0091C0", "name": "KODEX 미국10년국채액티브(H)"},
}
RETIREMENT_PENSION_REGIME_ALLOCATIONS = {}
for regime, allocation in REGIME_ALLOCATIONS.items():
    if regime == (False, False):
        # XLP + IEF is already the requested 50% / 50% defensive mix.
        pension_allocation = {
            RETIREMENT_PENSION_ETFS[source]["ticker"]: weight
            for source, weight in allocation.items()
        }
    else:
        risky_source, risky_weight = next(iter(allocation.items()))
        pension_allocation = {
            RETIREMENT_PENSION_ETFS[risky_source]["ticker"]: risky_weight * 0.7,
            RETIREMENT_PENSION_ETFS["IEF"]["ticker"]: 0.3,
        }
    RETIREMENT_PENSION_REGIME_ALLOCATIONS[regime] = pension_allocation

# Long-horizon validation uses the original US ETFs while preserving the
# retirement-pension risky/safe allocation constraint.
RETIREMENT_PENSION_LONG_TERM_REGIME_ALLOCATIONS = {
    (True, True): {"XLE": 0.7, "IEF": 0.3},
    (True, False): {"XLK": 0.7, "IEF": 0.3},
    (False, True): {"XLU": 0.7, "IEF": 0.3},
    (False, False): {"XLP": 0.5, "IEF": 0.5},
}


def retirement_pension_label(ticker: str) -> str:
    """Return the domestic ETF display name for a pension ticker or source key."""
    if ticker in {
        RETIREMENT_PENSION_BENCHMARK_ETF["ticker"],
        RETIREMENT_PENSION_BENCHMARK_ETF["code"],
    }:
        return RETIREMENT_PENSION_BENCHMARK_ETF["name"]
    for source, item in RETIREMENT_PENSION_ETFS.items():
        if ticker in {source, item["code"], item["ticker"]}:
            return item["name"]
    return ticker


def retirement_pension_backtest_tickers() -> list[str]:
    """Return every domestic ETF required for pension-only comparison."""
    return [RETIREMENT_PENSION_BENCHMARK_ETF["ticker"], *[item["ticker"] for item in RETIREMENT_PENSION_ETFS.values()]]


def retirement_pension_allocations(regime: Tuple[bool, bool]) -> Dict[str, float]:
    """Return Inflation Compass weights subject to the 70% risky limit."""
    try:
        return dict(RETIREMENT_PENSION_REGIME_ALLOCATIONS[regime])
    except KeyError as exc:
        raise ValueError(f"Unknown Inflation Compass regime: {regime}") from exc


@dataclass(frozen=True)
class InflationCompassSignal:
    as_of: pd.Timestamp
    growth_on: bool
    inflation_on: bool
    target_allocations: Dict[str, float]

    @property
    def regime(self) -> Tuple[bool, bool]:
        return self.growth_on, self.inflation_on


def rolling_slope(series: pd.Series, window: int = 60) -> pd.Series:
    """Rolling ordinary-least-squares slope with an evenly spaced x-axis."""
    x = np.arange(window, dtype=float)
    centered_x = x - x.mean()
    denominator = np.square(centered_x).sum()

    def slope(values: np.ndarray) -> float:
        return float((centered_x * (values - values.mean())).sum() / denominator)

    return series.rolling(window).apply(slope, raw=True)


def compute_inflation_compass_signals(
    prices: pd.DataFrame, t5yie: pd.Series
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Compute look-ahead-safe daily regime signals and asset returns."""
    missing = set(INFLATION_COMPASS_TICKERS) - set(prices.columns)
    if missing:
        raise ValueError(f"Missing Inflation Compass prices: {', '.join(sorted(missing))}")

    prices = prices.sort_index().loc[:, list(INFLATION_COMPASS_TICKERS)]
    returns = prices.pct_change(fill_method=None)
    breakeven = t5yie.sort_index().reindex(prices.index).ffill()

    spy_average = prices["SPY"].rolling(200).mean()
    growth_on = prices["SPY"] > spy_average
    positive_return = sum(returns[ticker] * weight for ticker, weight in POSITIVE_BASKET.items())
    negative_return = sum(returns[ticker] * weight for ticker, weight in NEGATIVE_BASKET.items())
    basket_valid = positive_return.notna() & negative_return.notna()
    positive_equity = (1 + positive_return.where(basket_valid, 0)).cumprod().where(basket_valid)
    negative_equity = (1 + negative_return.where(basket_valid, 0)).cumprod().where(basket_valid)
    indicator_slope = rolling_slope(positive_equity / negative_equity)
    asset_momentum_on = indicator_slope > 0

    breakeven_60_days_ago = breakeven.shift(60)
    inflation_on = (breakeven > 2.0) & (
        (breakeven > breakeven_60_days_ago) | asset_momentum_on
    )
    valid = (
        spy_average.notna()
        & indicator_slope.notna()
        & breakeven.notna()
        & breakeven_60_days_ago.notna()
    )
    signals = pd.DataFrame({"growth_on": growth_on, "inflation_on": inflation_on}).loc[valid]
    return signals, returns


def month_end_dates(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Return the final available trading date in each calendar month."""
    values = pd.Series(index, index=index)
    return pd.DatetimeIndex(values.groupby([index.year, index.month]).last().values)


class InflationCompassStrategy:
    """Calculate current and historical Inflation Compass allocations."""

    def __init__(self, cache: Optional[DataCache] = None):
        self.cache = cache or get_cache()

    def select(self, as_of: Optional[date] = None, profile: str = "default") -> InflationCompassSignal:
        if profile not in {"default", "retirement_pension"}:
            raise ValueError(f"Unknown Inflation Compass profile: {profile}")

        end = pd.Timestamp(as_of or date.today())
        fetch_start = max(
            pd.Timestamp(BACKTEST.MIN_START_DATE), end - pd.DateOffset(years=2)
        )
        prices = self.cache.get_incremental_data(
            list(INFLATION_COMPASS_TICKERS), fetch_start, end
        )
        t5yie = self.cache.get_fred_series("T5YIE", fetch_start, end)
        signals, _ = compute_inflation_compass_signals(prices, t5yie)
        if signals.empty:
            raise ValueError("Inflation Compass signal cannot be calculated for the selected date")

        signal_date = signals.index[-1]
        growth_on = bool(signals.iloc[-1]["growth_on"])
        inflation_on = bool(signals.iloc[-1]["inflation_on"])
        return InflationCompassSignal(
            as_of=signal_date,
            growth_on=growth_on,
            inflation_on=inflation_on,
            target_allocations=dict(retirement_pension_allocations((growth_on, inflation_on))
                                    if profile == "retirement_pension" else REGIME_ALLOCATIONS[(growth_on, inflation_on)]),
        )
