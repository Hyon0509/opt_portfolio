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

    def select(self, as_of: Optional[date] = None) -> InflationCompassSignal:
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
            target_allocations=dict(REGIME_ALLOCATIONS[(growth_on, inflation_on)]),
        )
