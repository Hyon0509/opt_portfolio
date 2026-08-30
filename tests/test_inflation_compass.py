import numpy as np
import pandas as pd
import pytest

from src.opt_portfolio.analysis.comparison import StrategyComparisonBacktest
from src.opt_portfolio.config import ASSETS
from src.opt_portfolio.core.portfolio import Portfolio
from src.opt_portfolio.strategies.inflation_compass import (
    INFLATION_COMPASS_TICKERS,
    compute_inflation_compass_signals,
    RETIREMENT_PENSION_LONG_TERM_BENCHMARK_NAME,
    RETIREMENT_PENSION_LONG_TERM_REGIME_ALLOCATIONS,
    RETIREMENT_PENSION_ETFS,
    RETIREMENT_PENSION_LONG_TERM_STRATEGY_NAME,
    retirement_pension_backtest_tickers,
    retirement_pension_label,
)


def make_prices(periods=900):
    index = pd.bdate_range("2002-01-01", periods=periods)
    tickers = sorted(
        set(
            INFLATION_COMPASS_TICKERS
            + ASSETS.AGGRESSIVE_TICKERS
            + ASSETS.PROTECTIVE_TICKERS
        )
    )
    prices = pd.DataFrame(index=index)
    for offset, ticker in enumerate(tickers):
        daily_growth = 0.0002 + offset * 0.00001
        prices[ticker] = 100 * np.power(1 + daily_growth, np.arange(periods))

    prices["SPY"] = 100 * np.power(1.0005, np.arange(periods))
    for ticker in ("XLE", "XLI", "XLF", "XLB"):
        prices[ticker] = 100 * np.power(1.0007, np.arange(periods))
    for ticker in ("XLU", "XLV", "XLP"):
        prices[ticker] = 100 * np.power(1.0001, np.arange(periods))
    return prices


def test_inflation_compass_signal_calculation():
    prices = make_prices()
    t5yie = pd.Series(np.linspace(2.1, 3.0, len(prices)), index=prices.index)

    signals, returns = compute_inflation_compass_signals(
        prices[list(INFLATION_COMPASS_TICKERS)], t5yie
    )

    assert not signals.empty
    assert bool(signals.iloc[-1]["growth_on"])
    assert bool(signals.iloc[-1]["inflation_on"])
    assert returns.index.equals(prices.index)


def test_comparison_has_common_one_dollar_path():
    prices = make_prices()
    t5yie = pd.Series(np.linspace(2.1, 3.0, len(prices)), index=prices.index)
    engine = StrategyComparisonBacktest(transaction_cost=0.001)

    results = engine.run(
        "2003-03-31",
        prices.index[-1],
        prices=prices,
        t5yie=t5yie,
    )

    assert set(results) == {"VAA", "Inflation Compass", "SPY"}
    indexes = [result.equity_curve.index for result in results.values()]
    assert indexes[0].equals(indexes[1]) and indexes[1].equals(indexes[2])
    assert all(result.equity_curve.iloc[0] == pytest.approx(1.0) for result in results.values())
    assert all(result.end_equity > 0 for result in results.values())


def test_comparison_rejects_start_before_t5yie_minimum():
    engine = StrategyComparisonBacktest()
    with pytest.raises(ValueError, match="2003-03-31"):
        engine.run("2003-03-30", "2004-01-01", prices=pd.DataFrame(), t5yie=pd.Series())


def test_custom_allocation_rebalance_uses_additional_cash(monkeypatch):
    portfolio = Portfolio.from_dict({"XLE": 10})
    monkeypatch.setattr(
        portfolio,
        "_fetch_current_prices",
        lambda tickers: {ticker: 100.0 for ticker in tickers},
    )

    result = portfolio.calculate_rebalance(
        additional_cash=1000,
        target_allocations={"XLP": 0.5, "IEF": 0.5},
    )

    assert result["target_allocations"] == {"XLP": 0.5, "IEF": 0.5}
    assert result["additional_cash"] == 1000
    assert result["transactions"]["XLE"]["action"] == "SELL"
    assert result["optimized_portfolio"] == {"XLP": 10, "IEF": 10}


def test_rebalance_fetches_prices_once_for_custom_allocation(monkeypatch):
    portfolio = Portfolio.from_dict({"XLE": 10})
    fetch_calls = []

    def fetch_prices(tickers):
        fetch_calls.append(list(tickers))
        return {ticker: 100.0 for ticker in tickers}

    monkeypatch.setattr(portfolio, "_fetch_current_prices", fetch_prices)

    portfolio.calculate_rebalance(
        additional_cash=1000,
        target_allocations={"XLP": 0.5, "IEF": 0.5},
    )

    assert len(fetch_calls) == 1
    assert set(fetch_calls[0]) == {"XLE", "XLP", "IEF"}


def test_vaa_selected_core_weight_is_added_not_overwritten(monkeypatch):
    portfolio = Portfolio()
    monkeypatch.setattr(
        portfolio,
        "_fetch_current_prices",
        lambda tickers: {ticker: 100.0 for ticker in tickers},
    )

    result = portfolio.calculate_rebalance(selected_etf="SPY", additional_cash=1000)

    assert result["target_allocations"]["SPY"] == pytest.approx(0.625)
    assert sum(result["target_allocations"].values()) == pytest.approx(1.0)

def test_retirement_pension_label_uses_domestic_etf_names():
    for source, etf in RETIREMENT_PENSION_ETFS.items():
        assert retirement_pension_label(source) == etf["name"]
        assert retirement_pension_label(etf["ticker"]) == etf["name"]
        assert retirement_pension_label(etf["code"]) == etf["name"]

    assert retirement_pension_label("379800") == "KODEX 미국S&P500"
    assert retirement_pension_label("SPY") == "SPY"

def test_retirement_pension_uses_common_domestic_data_window():
    index = pd.bdate_range("2024-01-01", "2026-08-28")
    prices = pd.DataFrame(index=index)
    for offset, ticker in enumerate(INFLATION_COMPASS_TICKERS):
        prices[ticker] = 100 * np.power(1.0002 + offset * 0.00001, np.arange(len(index)))
    prices["SPY"] = 100 * np.power(1.0005, np.arange(len(index)))
    for ticker in ("XLE", "XLI", "XLF", "XLB"):
        prices[ticker] = 100 * np.power(1.0007, np.arange(len(index)))
    for ticker in ("XLU", "XLV", "XLP"):
        prices[ticker] = 100 * np.power(1.0001, np.arange(len(index)))

    late_start = pd.Timestamp("2025-08-19")
    for offset, ticker in enumerate(retirement_pension_backtest_tickers()):
        values = 100 * np.power(1.0003 + offset * 0.00002, np.arange(len(index)))
        prices[ticker] = values
    prices.loc[prices.index < late_start, "0091C0.KS"] = np.nan

    t5yie = pd.Series(np.linspace(2.1, 3.0, len(index)), index=index)
    engine = StrategyComparisonBacktest(transaction_cost=0.001)

    window_start, window_end = engine.get_retirement_pension_data_window(
        index[-1], prices=prices
    )
    results = engine.run_retirement_pension(
        "2003-03-31", index[-1], prices=prices, t5yie=t5yie
    )

    assert window_start == late_start
    assert window_end == index[-1]
    assert set(results) == {"Inflation Compass (퇴직연금)", "KODEX 미국S&P500 70/30"}
    assert all(result.returns.index[0] >= late_start for result in results.values())
    assert all(result.end_equity > 0 for result in results.values())


def test_long_term_retirement_pension_uses_us_etfs_and_monthly_7030_benchmark():
    prices = make_prices()
    t5yie = pd.Series(np.linspace(2.1, 3.0, len(prices)), index=prices.index)
    results = StrategyComparisonBacktest(transaction_cost=0.001).run_retirement_pension_long_term(
        "2003-03-31", prices.index[-1], prices=prices, t5yie=t5yie
    )

    assert set(results) == {
        RETIREMENT_PENSION_LONG_TERM_STRATEGY_NAME,
        RETIREMENT_PENSION_LONG_TERM_BENCHMARK_NAME,
    }
    indexes = [result.returns.index for result in results.values()]
    assert indexes[0].equals(indexes[1])
    assert all(result.equity_curve.iloc[0] == pytest.approx(1.0) for result in results.values())

    strategy_transactions = results[RETIREMENT_PENSION_LONG_TERM_STRATEGY_NAME].transactions
    assert strategy_transactions
    assert all(sum(item["weights"].values()) == pytest.approx(1.0) for item in strategy_transactions)
    assert all(
        item["weights"] == {"SPY": 0.7, "IEF": 0.3}
        for item in results[RETIREMENT_PENSION_LONG_TERM_BENCHMARK_NAME].transactions
    )
    assert RETIREMENT_PENSION_LONG_TERM_REGIME_ALLOCATIONS == {
        (True, True): {"XLE": 0.7, "IEF": 0.3},
        (True, False): {"XLK": 0.7, "IEF": 0.3},
        (False, True): {"XLU": 0.7, "IEF": 0.3},
        (False, False): {"XLP": 0.5, "IEF": 0.5},
    }
