import numpy as np
import pandas as pd
import pytest

from src.opt_portfolio.analysis.comparison import StrategyComparisonBacktest
from src.opt_portfolio.config import ASSETS
from src.opt_portfolio.core.portfolio import Portfolio
from src.opt_portfolio.strategies.inflation_compass import (
    INFLATION_COMPASS_TICKERS,
    compute_inflation_compass_signals,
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
