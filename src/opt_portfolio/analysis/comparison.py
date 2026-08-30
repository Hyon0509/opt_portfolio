"""Daily-path comparison of VAA, Inflation Compass, and SPY buy-and-hold."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from ..config import ASSETS, BACKTEST
from ..core.cache import DataCache, get_cache
from ..strategies.inflation_compass import (
    INFLATION_COMPASS_TICKERS,
    REGIME_ALLOCATIONS,
    compute_inflation_compass_signals,
    month_end_dates,
    RETIREMENT_PENSION_BENCHMARK_ETF,
    RETIREMENT_PENSION_BENCHMARK_NAME,
    RETIREMENT_PENSION_ETFS,
    RETIREMENT_PENSION_LONG_TERM_BENCHMARK_NAME,
    RETIREMENT_PENSION_LONG_TERM_REGIME_ALLOCATIONS,
    RETIREMENT_PENSION_LONG_TERM_STRATEGY_NAME,
    RETIREMENT_PENSION_REGIME_ALLOCATIONS,
    RETIREMENT_PENSION_STRATEGY_NAME,
    retirement_pension_backtest_tickers,
)
from ..strategies.momentum import MomentumAnalyzer


@dataclass(frozen=True)
class ComparisonResult:
    strategy_name: str
    equity_curve: pd.Series
    returns: pd.Series
    cagr: float
    volatility: float
    sharpe_ratio: float
    max_drawdown: float
    end_equity: float
    transactions: List[Dict]


class StrategyComparisonBacktest:
    """Run all comparison strategies over one common daily return path."""

    def __init__(
        self,
        transaction_cost: float = BACKTEST.TRANSACTION_COST,
        cache: Optional[DataCache] = None,
    ):
        self.transaction_cost = transaction_cost
        self.cache = cache
        self.momentum = MomentumAnalyzer(use_cache=False)

    def run(
        self,
        start_date,
        end_date=None,
        prices: Optional[pd.DataFrame] = None,
        t5yie: Optional[pd.Series] = None,
    ) -> Dict[str, ComparisonResult]:
        start = pd.Timestamp(start_date).normalize()
        end = pd.Timestamp(end_date or pd.Timestamp.today()).normalize()
        minimum = pd.Timestamp(BACKTEST.MIN_START_DATE)
        if start < minimum:
            raise ValueError(f"Backtest start date cannot be before {BACKTEST.MIN_START_DATE}")
        if end <= start:
            raise ValueError("Backtest end date must be after the start date")

        aggressive = list(ASSETS.AGGRESSIVE_TICKERS)
        protective = list(ASSETS.PROTECTIVE_TICKERS)
        all_tickers = sorted(
            set(aggressive + protective + list(INFLATION_COMPASS_TICKERS))
        )
        fetch_start = start - pd.DateOffset(days=400)
        if prices is None:
            cache = self.cache or get_cache()
            prices = cache.get_incremental_data(all_tickers, fetch_start, end)
        if prices.empty:
            raise ValueError("No market price data is available")
        prices = prices.sort_index().loc[:end]

        if t5yie is None:
            cache = self.cache or get_cache()
            t5yie = cache.get_fred_series("T5YIE", minimum, end)
        if t5yie.empty:
            raise ValueError("T5YIE data is unavailable")

        ic_signals, asset_returns = compute_inflation_compass_signals(
            prices.loc[:, list(INFLATION_COMPASS_TICKERS)], t5yie
        )
        ic_positions = self._build_inflation_positions(ic_signals)
        vaa_positions = self._build_vaa_positions(prices, aggressive, protective)

        vaa_returns, vaa_transactions = self._simulate_positions(
            vaa_positions, prices.pct_change(fill_method=None)
        )
        ic_returns, ic_transactions = self._simulate_positions(ic_positions, asset_returns)
        spy_returns = prices["SPY"].pct_change(fill_method=None).rename("SPY")

        common = pd.concat(
            {
                "VAA": vaa_returns,
                "Inflation Compass": ic_returns,
                "SPY": spy_returns,
            },
            axis=1,
            join="inner",
        ).loc[start:end].dropna()
        if common.empty:
            raise ValueError("The three strategies have no common calculable backtest period")
        common.iloc[0] = 0.0

        transactions = {
            "VAA": vaa_transactions,
            "Inflation Compass": ic_transactions,
            "SPY": [],
        }
        return {
            name: self._build_result(name, common[name], transactions[name])
            for name in common.columns
        }

    def get_retirement_pension_data_window(self, end_date=None, prices=None):
        """Return the common price window for every domestic pension ETF."""
        end = pd.Timestamp(end_date or pd.Timestamp.today()).normalize()
        minimum = pd.Timestamp(BACKTEST.MIN_START_DATE)
        tickers = retirement_pension_backtest_tickers()

        if prices is None:
            cache = self.cache or get_cache()
            prices = cache.get_incremental_data(tickers, minimum, end)
        if prices.empty:
            raise ValueError("No pension ETF price data is available")

        prices = prices.sort_index().loc[:end]
        missing = sorted(set(tickers) - set(prices.columns))
        if missing:
            raise ValueError(f"Missing pension ETF prices: {', '.join(missing)}")

        first_dates = prices.loc[:, tickers].apply(lambda series: series.dropna().index.min())
        last_dates = prices.loc[:, tickers].apply(lambda series: series.dropna().index.max())
        unavailable = first_dates[first_dates.isna()].index.tolist()
        if unavailable:
            raise ValueError(f"Unavailable pension ETF prices: {', '.join(unavailable)}")

        window_start = pd.Timestamp(first_dates.max()).normalize()
        window_end = pd.Timestamp(last_dates.min()).normalize()
        if window_end <= window_start:
            raise ValueError("Pension ETF prices do not have an overlapping date range")
        return window_start, window_end

    def run_retirement_pension(self, start_date, end_date=None, prices=None, t5yie=None):
        """Compare pension Inflation Compass with a domestic 70/30 benchmark."""
        start = pd.Timestamp(start_date).normalize()
        end = pd.Timestamp(end_date or pd.Timestamp.today()).normalize()
        minimum = pd.Timestamp(BACKTEST.MIN_START_DATE)
        if start < minimum:
            raise ValueError(f"Backtest start date cannot be before {BACKTEST.MIN_START_DATE}")
        if end <= start:
            raise ValueError("Backtest end date must be after the start date")

        pension_tickers = [item["ticker"] for item in RETIREMENT_PENSION_ETFS.values()]
        benchmark_ticker = RETIREMENT_PENSION_BENCHMARK_ETF["ticker"]
        fetch_start = start - pd.DateOffset(days=400)

        if prices is None:
            cache = self.cache or get_cache()
            prices = cache.get_incremental_data(
                list(INFLATION_COMPASS_TICKERS) + [benchmark_ticker] + pension_tickers,
                fetch_start,
                end,
            )
        if prices.empty:
            raise ValueError("No market price data is available")

        prices = prices.sort_index().loc[:end]
        required = list(INFLATION_COMPASS_TICKERS) + pension_tickers + [benchmark_ticker]
        missing = sorted(set(required) - set(prices.columns))
        if missing:
            raise ValueError(f"Missing pension backtest prices: {', '.join(missing)}")

        pension_start, pension_end = self.get_retirement_pension_data_window(end, prices=prices)
        start = max(start, pension_start)
        end = min(end, pension_end)
        if end <= start:
            raise ValueError(
                "The selected period is outside the common pension ETF data window "
                f"({pension_start.date()} to {pension_end.date()})"
            )

        if t5yie is None:
            cache = self.cache or get_cache()
            t5yie = cache.get_fred_series("T5YIE", minimum, end)
        if t5yie.empty:
            raise ValueError("T5YIE data is unavailable")

        signal_prices = prices.loc[:, list(INFLATION_COMPASS_TICKERS)].dropna()
        signals, _ = compute_inflation_compass_signals(signal_prices, t5yie)
        if signals.empty:
            raise ValueError("Inflation Compass signals are unavailable for the selected period")

        pension_prices = prices.loc[:, pension_tickers + [benchmark_ticker]].dropna(how="all")
        pension_returns = pension_prices.pct_change(fill_method=None)
        ic_positions = self._clip_positions(
            self._build_inflation_positions(signals, RETIREMENT_PENSION_REGIME_ALLOCATIONS),
            start,
            end,
        )
        safe = RETIREMENT_PENSION_ETFS["IEF"]["ticker"]
        benchmark_positions = self._clip_positions(
            self._build_fixed_positions(
                pension_returns[[benchmark_ticker, safe]].dropna().index,
                {benchmark_ticker: 0.7, safe: 0.3},
            ),
            start,
            end,
        )
        ic_returns, ic_transactions = self._simulate_positions(ic_positions, pension_returns)
        benchmark_returns, benchmark_transactions = self._simulate_positions(benchmark_positions, pension_returns)
        common = pd.concat(
            {
                RETIREMENT_PENSION_STRATEGY_NAME: ic_returns,
                RETIREMENT_PENSION_BENCHMARK_NAME: benchmark_returns,
            },
            axis=1,
            join="inner",
        ).loc[start:end].dropna()

        if common.empty:
            raise ValueError(
                "The pension strategies have no common calculable backtest period "
                f"inside {pension_start.date()} to {pension_end.date()}"
            )
        common.iloc[0] = 0.0
        transactions = {
            RETIREMENT_PENSION_STRATEGY_NAME: ic_transactions,
            RETIREMENT_PENSION_BENCHMARK_NAME: benchmark_transactions,
        }

        return {name: self._build_result(name, common[name], transactions[name]) for name in common.columns}


    def run_retirement_pension_long_term(
        self, start_date, end_date=None, prices=None, t5yie=None
    ):
        """Validate the retirement-pension allocation with long-lived US ETFs."""
        start = pd.Timestamp(start_date).normalize()
        end = pd.Timestamp(end_date or pd.Timestamp.today()).normalize()
        minimum = pd.Timestamp(BACKTEST.MIN_START_DATE)
        if start < minimum:
            raise ValueError(f"Backtest start date cannot be before {BACKTEST.MIN_START_DATE}")
        if end <= start:
            raise ValueError("Backtest end date must be after the start date")

        required = list(INFLATION_COMPASS_TICKERS)
        fetch_start = start - pd.DateOffset(days=400)
        if prices is None:
            cache = self.cache or get_cache()
            prices = cache.get_incremental_data(required, fetch_start, end)
        if prices.empty:
            raise ValueError("No market price data is available")

        prices = prices.sort_index().loc[:end]
        missing = sorted(set(required) - set(prices.columns))
        if missing:
            raise ValueError(f"Missing long-term pension backtest prices: {', '.join(missing)}")

        if t5yie is None:
            cache = self.cache or get_cache()
            t5yie = cache.get_fred_series("T5YIE", minimum, end)
        if t5yie.empty:
            raise ValueError("T5YIE data is unavailable")

        signal_prices = prices.loc[:, required].dropna()
        signals, _ = compute_inflation_compass_signals(signal_prices, t5yie)
        if signals.empty:
            raise ValueError("Inflation Compass signals are unavailable for the selected period")

        asset_returns = prices.loc[:, required].pct_change(fill_method=None)
        ic_positions = self._clip_positions(
            self._build_inflation_positions(
                signals, RETIREMENT_PENSION_LONG_TERM_REGIME_ALLOCATIONS
            ),
            start,
            end,
        )
        benchmark_positions = self._clip_positions(
            self._build_fixed_positions(
                asset_returns[["SPY", "IEF"]].dropna().index,
                {"SPY": 0.7, "IEF": 0.3},
            ),
            start,
            end,
        )
        ic_returns, ic_transactions = self._simulate_positions(ic_positions, asset_returns)
        benchmark_returns, benchmark_transactions = self._simulate_positions(
            benchmark_positions, asset_returns
        )
        common = pd.concat(
            {
                RETIREMENT_PENSION_LONG_TERM_STRATEGY_NAME: ic_returns,
                RETIREMENT_PENSION_LONG_TERM_BENCHMARK_NAME: benchmark_returns,
            },
            axis=1,
            join="inner",
        ).loc[start:end].dropna()
        if common.empty:
            raise ValueError("The long-term pension strategies have no common calculable backtest period")
        common.iloc[0] = 0.0
        transactions = {
            RETIREMENT_PENSION_LONG_TERM_STRATEGY_NAME: ic_transactions,
            RETIREMENT_PENSION_LONG_TERM_BENCHMARK_NAME: benchmark_transactions,
        }
        return {
            name: self._build_result(name, common[name], transactions[name])
            for name in common.columns
        }

    @staticmethod
    def _clip_positions(positions, start, end):
        return [
            (decision, period_end, weights)
            for decision, period_end, weights in positions
            if period_end >= start and decision <= end
        ]

    @staticmethod
    def _build_fixed_positions(index, weights):
        ends = month_end_dates(index)
        return [(decision, period_end, dict(weights)) for decision, period_end in zip(ends[:-1], ends[1:])]

    def _build_vaa_positions(
        self,
        prices: pd.DataFrame,
        aggressive: List[str],
        protective: List[str],
    ) -> List[Tuple[pd.Timestamp, pd.Timestamp, Dict[str, float]]]:
        aggressive_momentum = self.momentum.calculate_momentum_score(
            self.momentum.calculate_returns(prices[aggressive])
        )
        protective_momentum = self.momentum.calculate_momentum_score(
            self.momentum.calculate_returns(prices[protective])
        )
        valid_index = aggressive_momentum.index.intersection(protective_momentum.index)
        ends = month_end_dates(valid_index)
        positions = []
        for decision_date, period_end in zip(ends[:-1], ends[1:]):
            aggressive_scores = aggressive_momentum.loc[:decision_date].iloc[-1]
            if (aggressive_scores < 0).any():
                selected = protective_momentum.loc[:decision_date].iloc[-1].idxmax()
            else:
                selected = aggressive_scores.idxmax()
            positions.append((decision_date, period_end, {selected: 1.0}))
        return positions

    @staticmethod
    def _build_inflation_positions(
        signals: pd.DataFrame,
        allocations: Optional[Dict[Tuple[bool, bool], Dict[str, float]]] = None,
    ) -> List[Tuple[pd.Timestamp, pd.Timestamp, Dict[str, float]]]:
        allocations = allocations or REGIME_ALLOCATIONS
        ends = month_end_dates(signals.index)
        positions = []
        for decision_date, period_end in zip(ends[:-1], ends[1:]):
            row = signals.loc[decision_date]
            regime = bool(row["growth_on"]), bool(row["inflation_on"])
            positions.append(
                (decision_date, period_end, dict(allocations[regime]))
            )
        return positions

    def _simulate_positions(
        self,
        positions: List[Tuple[pd.Timestamp, pd.Timestamp, Dict[str, float]]],
        asset_returns: pd.DataFrame,
    ) -> Tuple[pd.Series, List[Dict]]:
        if not positions:
            return pd.Series(dtype=float), []

        daily_returns = pd.Series(np.nan, index=asset_returns.index, dtype=float)
        previous_weights: Dict[str, float] = {}
        transactions = []
        for decision_date, period_end, weights in positions:
            mask = (asset_returns.index > decision_date) & (asset_returns.index <= period_end)
            period = asset_returns.loc[mask, list(weights)]
            portfolio_return = sum(period[ticker] * weight for ticker, weight in weights.items())
            turnover = sum(
                abs(weights.get(ticker, 0) - previous_weights.get(ticker, 0))
                for ticker in set(weights) | set(previous_weights)
            )
            if not portfolio_return.empty and turnover > 0:
                first_trade_day = portfolio_return.index[0]
                portfolio_return.loc[first_trade_day] = (
                    (1 + portfolio_return.loc[first_trade_day])
                    * (1 - turnover * self.transaction_cost)
                    - 1
                )
            daily_returns.loc[portfolio_return.index] = portfolio_return
            transactions.append(
                {
                    "decision_date": decision_date,
                    "period_end": period_end,
                    "weights": weights,
                    "turnover": turnover,
                }
            )
            previous_weights = weights

        daily_returns.loc[positions[0][0]] = 0.0
        return daily_returns.loc[positions[0][0] : positions[-1][1]], transactions

    @staticmethod
    def _build_result(
        name: str, returns: pd.Series, transactions: List[Dict]
    ) -> ComparisonResult:
        equity = (1 + returns).cumprod()
        elapsed_years = len(returns) / 252
        cagr = equity.iloc[-1] ** (1 / elapsed_years) - 1 if elapsed_years > 0 else 0.0
        volatility = returns.std() * np.sqrt(252)
        sharpe = returns.mean() * 252 / volatility if volatility > 0 else 0.0
        max_drawdown = (equity / equity.cummax() - 1).min()
        return ComparisonResult(
            strategy_name=name,
            equity_curve=equity.rename(name),
            returns=returns.rename(name),
            cagr=float(cagr),
            volatility=float(volatility),
            sharpe_ratio=float(sharpe),
            max_drawdown=float(max_drawdown),
            end_equity=float(equity.iloc[-1]),
            transactions=transactions,
        )
