from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
import sys
from typing import Dict, List

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

# Allow running from repo root or from this file directly
SRC_PATH = Path(__file__).resolve().parents[2]
if str(SRC_PATH) not in sys.path:
    sys.path.insert(0, str(SRC_PATH))

from opt_portfolio.config import ALLOCATION, ASSETS, BACKTEST
from opt_portfolio.core.portfolio import Portfolio
from opt_portfolio.strategies.vaa import VAAStrategy
from opt_portfolio.strategies.momentum import MomentumAnalyzer
from opt_portfolio.strategies.inflation_compass import (
    InflationCompassStrategy,
    REGIME_ALLOCATIONS,
    RETIREMENT_PENSION_STRATEGY_NAME,
    RETIREMENT_PENSION_REGIME_ALLOCATIONS,
    retirement_pension_label,
)
from opt_portfolio.analysis.backtest import BacktestEngine
from opt_portfolio.analysis.comparison import StrategyComparisonBacktest


# -----------------------------
# Page / theme helpers
# -----------------------------
st.set_page_config(
    page_title="Opt Portfolio Mobile",
    page_icon="📱",
    layout="centered",
    initial_sidebar_state="collapsed",
)


def inject_mobile_css() -> None:
    st.markdown(
        """
        <style>
            .main .block-container {
                max-width: 760px;
                padding-top: 1rem;
                padding-bottom: 4rem;
                padding-left: 0.9rem;
                padding-right: 0.9rem;
            }
            div[data-testid="stMetric"] {
                border: 1px solid rgba(128,128,128,0.18);
                border-radius: 14px;
                padding: 0.75rem 0.9rem;
                background: rgba(250,250,250,0.45);
            }
            .ticker-pill {
                display: inline-block;
                padding: 0.2rem 0.55rem;
                margin: 0.1rem 0.2rem 0.1rem 0;
                border-radius: 999px;
                font-size: 0.85rem;
                border: 1px solid rgba(128,128,128,0.25);
            }
            .section-card {
                border: 1px solid rgba(128,128,128,0.18);
                border-radius: 16px;
                padding: 0.9rem 0.95rem;
                margin-bottom: 0.8rem;
            }
            .small-caption {
                color: #6b7280;
                font-size: 0.85rem;
            }
            h1, h2, h3 {
                letter-spacing: -0.02em;
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


inject_mobile_css()


# -----------------------------
# Session state
# -----------------------------
def init_state() -> None:
    defaults = {
        "selected_etf": None,
        "vaa_result": None,
        "win_probs": None,
        "forecast_df": None,
        "backtest_results": None,
        "rebalancing_result": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


init_state()


# -----------------------------
# Utilities
# -----------------------------
def metric_card(label: str, value: str, help_text: str | None = None) -> None:
    st.metric(label=label, value=value, help=help_text)


@st.cache_data(show_spinner=False, ttl=3600)
def get_momentum_history(tickers: List[str], years: int) -> pd.DataFrame:
    analyzer = MomentumAnalyzer()
    end_date = date.today()
    start_date = end_date - timedelta(days=years * 365)
    return analyzer.calculate_historical_momentum(tickers, start_date, end_date)


@st.cache_data(show_spinner=False, ttl=3600)
def run_backtest_cached(years: int, strategies: tuple[str, ...]):
    engine = BacktestEngine()
    return engine.run_vaa_backtest(years=years, strategies=list(strategies))


@st.cache_data(show_spinner=False, ttl=3600)
def run_mobile_comparison_cached(start_date: date, end_date: date, cost: float):
    return StrategyComparisonBacktest(transaction_cost=cost).run(start_date, end_date)

@st.cache_data(show_spinner=False, ttl=3600)
def run_mobile_pension_comparison_cached(start_date: date, end_date: date, cost: float):
    return StrategyComparisonBacktest(transaction_cost=cost).run_retirement_pension(start_date, end_date)

@st.cache_data(show_spinner=False, ttl=3600)
def run_mobile_pension_long_term_comparison_cached(start_date: date, end_date: date, cost: float):
    return StrategyComparisonBacktest(transaction_cost=cost).run_retirement_pension_long_term(
        start_date, end_date
    )


@st.cache_data(show_spinner=False, ttl=3600)
def get_mobile_pension_backtest_window_cached(end_date: date):
    start, end = StrategyComparisonBacktest().get_retirement_pension_data_window(end_date)
    return start.date(), end.date()


@st.cache_data(show_spinner=False, ttl=3600)
def get_mobile_inflation_signal(as_of: date, profile: str = "default"):
    return InflationCompassStrategy().select(as_of, profile=profile)


# -----------------------------
# Header / nav
# -----------------------------
st.title("📱 VAA + 영구포트 모바일")
st.caption("iPhone에서도 쓰기 쉽게 다시 구성한 Streamlit UI")

page = st.segmented_control(
    "메뉴",
    options=["홈", "VAA 분석", "리밸런싱", "백테스트", "도움말"],
    default="홈",
    selection_mode="single",
)


# -----------------------------
# Home
# -----------------------------
def render_home() -> None:
    st.markdown('<div class="section-card">', unsafe_allow_html=True)
    st.subheader("빠른 시작")
    st.write("1) 먼저 **VAA 분석**에서 이번 달 선택 ETF를 구합니다.")
    st.write("2) 그 다음 **리밸런싱**에서 현재 보유 수량과 추가 투자금을 입력합니다.")
    st.write("3) 마지막으로 **백테스트**에서 전략 성과를 확인합니다.")
    st.markdown("</div>", unsafe_allow_html=True)

    col1, col2 = st.columns(2)
    with col1:
        selected = st.session_state.selected_etf or "-"
        metric_card("선택 ETF", selected)
    with col2:
        mode = "대기 중"
        if st.session_state.vaa_result is not None:
            mode = "방어 모드" if st.session_state.vaa_result.is_defensive else "성장 모드"
        metric_card("현재 상태", mode)

    st.markdown('<div class="section-card">', unsafe_allow_html=True)
    st.subheader("기본 자산 구성")
    pills = ["SPY", "TLT", "GLD", "BIL"]
    if st.session_state.selected_etf:
        pills.insert(0, st.session_state.selected_etf)
    st.markdown("".join([f'<span class="ticker-pill">{x}</span>' for x in pills]), unsafe_allow_html=True)
    st.caption("기본 구조: 선택 ETF 50% + SPY/TLT/GLD/BIL 각 12.5%")
    st.markdown("</div>", unsafe_allow_html=True)


# -----------------------------
# VAA analysis
# -----------------------------
def render_vaa_page() -> None:
    st.subheader("VAA ETF 선택")

    analysis_date = st.date_input("분석 기준일", value=date.today(), max_value=date.today())
    show_forecast = st.toggle("승률 보기", value=True)

    if st.button("VAA 분석 실행", type="primary", use_container_width=True):
        with st.spinner("시장 분석 중..."):
            try:
                vaa = VAAStrategy(use_forecasting=True)
                result = vaa.select(analysis_date)
                st.session_state.vaa_result = result
                st.session_state.selected_etf = result.selected_etf

                if show_forecast:
                    win_probs, forecast_df = vaa.get_win_probabilities(analysis_date)
                    st.session_state.win_probs = win_probs
                    st.session_state.forecast_df = forecast_df
                else:
                    st.session_state.win_probs = None
                    st.session_state.forecast_df = None
            except Exception as e:
                st.error(f"분석 실패: {e}")
                return

    result = st.session_state.vaa_result
    if result is None:
        st.info("아직 분석 결과가 없습니다. 위 버튼을 눌러 실행하세요.")
        return

    if result.is_defensive:
        st.warning("방어 모드: 공격 자산군 중 음의 모멘텀이 감지되었습니다.")
    else:
        st.success("성장 모드: 공격 자산군이 전반적으로 양호합니다.")

    st.markdown('<div class="section-card">', unsafe_allow_html=True)
    st.markdown(f"### 선택 ETF: **{result.selected_etf}**")
    c1, c2 = st.columns(2)
    with c1:
        metric_card("공격 1위", str(result.aggressive_ranking.index[0]) if not result.aggressive_ranking.empty else "-")
    with c2:
        metric_card("방어 1위", str(result.protective_ranking.index[0]) if not result.protective_ranking.empty else "-")
    st.markdown("</div>", unsafe_allow_html=True)

    with st.expander("공격 자산 랭킹", expanded=True):
        if not result.aggressive_ranking.empty:
            st.dataframe(result.aggressive_ranking.round(2), hide_index=False, use_container_width=True)

    with st.expander("방어 자산 랭킹", expanded=False):
        if not result.protective_ranking.empty:
            st.dataframe(result.protective_ranking.round(2), hide_index=False, use_container_width=True)

    if result.strategy_recommendations:
        rec_data = []
        for strategy, data in result.strategy_recommendations.items():
            if "asset" in data:
                rec_data.append(
                    {
                        "전략": strategy,
                        "추천 자산": data["asset"],
                        "점수": round(data["score"], 2),
                    }
                )
        if rec_data:
            with st.expander("전략별 추천", expanded=False):
                st.dataframe(pd.DataFrame(rec_data), hide_index=True, use_container_width=True)

    if st.session_state.win_probs is not None and len(st.session_state.win_probs) > 0:
        fig = px.bar(
            x=st.session_state.win_probs.values * 100,
            y=st.session_state.win_probs.index,
            orientation="h",
            labels={"x": "승률(%)", "y": "자산"},
            title="다음달 기준 승률",
        )
        fig.update_layout(height=320, margin=dict(l=10, r=10, t=50, b=10))
        st.plotly_chart(fig, use_container_width=True)

    st.markdown("### 모멘텀 히스토리")
    years = st.select_slider("조회 기간(년)", options=[1, 2, 3, 4, 5], value=2)
    asset_type = st.radio("자산군", ["공격", "방어"], horizontal=True)
    tickers = list(ASSETS.AGGRESSIVE_TICKERS) if asset_type == "공격" else list(ASSETS.PROTECTIVE_TICKERS)
    momentum_df = get_momentum_history(tickers, years)

    if not momentum_df.empty:
        fig = go.Figure()
        for ticker in momentum_df.columns:
            fig.add_trace(
                go.Scatter(
                    x=momentum_df.index,
                    y=momentum_df[ticker],
                    mode="lines",
                    name=ticker,
                )
            )
        fig.add_hline(y=0, line_dash="dash")
        fig.update_layout(
            title=f"{asset_type} 자산 모멘텀",
            height=380,
            margin=dict(l=10, r=10, t=45, b=10),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        )
        st.plotly_chart(fig, use_container_width=True)


# -----------------------------
# Rebalancing
# -----------------------------
def render_rebalancing_page() -> None:
    st.subheader("리밸런싱 계산")

    selected_etf = st.session_state.selected_etf
    if not selected_etf:
        st.warning("먼저 VAA 분석 탭에서 선택 ETF를 구하세요.")
        return

    st.success(f"현재 선택 ETF: {selected_etf}")

    defaults = {
        selected_etf: 0,
        "SPY": 0,
        "TLT": 0,
        "GLD": 0,
        "BIL": 0,
    }

    st.caption("모바일에서는 입력을 세로로 배치하는 편이 더 편합니다.")
    holdings = {}
    for ticker, default_value in defaults.items():
        holdings[ticker] = st.number_input(f"{ticker} 보유 수량", min_value=0, value=default_value, step=1)

    additional_cash = st.number_input("추가 투자금 ($)", min_value=0.0, value=0.0, step=100.0)

    if st.button("리밸런싱 계산", type="primary", use_container_width=True):
        with st.spinner("현재 가격과 목표 배분을 계산 중..."):
            try:
                portfolio = Portfolio.from_dict(holdings)
                portfolio.update_prices()
                recommendations = portfolio.calculate_rebalance(selected_etf, additional_cash)
                st.session_state.rebalancing_result = recommendations
            except Exception as e:
                st.error(f"계산 실패: {e}")
                return

    rec = st.session_state.rebalancing_result
    if not rec:
        return

    if "error" in rec:
        st.error(rec["error"])
        return

    c1, c2 = st.columns(2)
    with c1:
        metric_card("현재 가치", f"${rec['current_value']:,.0f}")
        metric_card("추가 투자금", f"${rec['additional_cash']:,.0f}")
    with c2:
        metric_card("목표 가치", f"${rec['total_target_value']:,.0f}")
        metric_card("최종 가치", f"${rec['final_portfolio_value']:,.0f}")

    tx_rows = []
    for ticker, trans in rec.get("transactions", {}).items():
        if trans["action"] == "SELL":
            amount = trans.get("proceeds", 0)
        else:
            amount = trans.get("cost", 0)
        tx_rows.append(
            {
                "ETF": ticker,
                "액션": trans["action"],
                "주식 수": trans["shares"],
                "가격": round(trans["price"], 2),
                "금액": round(amount, 2),
            }
        )

    st.markdown("### 거래 제안")
    if tx_rows:
        tx_df = pd.DataFrame(tx_rows)
        st.dataframe(tx_df, hide_index=True, use_container_width=True)
    else:
        st.success("현재 상태가 이미 목표 배분과 가깝습니다.")

    error_rows = []
    for ticker, error in rec.get("allocation_errors", {}).items():
        error_rows.append(
            {
                "ETF": ticker,
                "목표 %": round(error["target_percentage"], 1),
                "실제 %": round(error["actual_percentage"], 1),
                "오차 %": round(error["percentage_error"], 1),
            }
        )
    if error_rows:
        error_df = pd.DataFrame(error_rows)
        st.markdown("### 최종 배분 오차")
        st.dataframe(error_df, hide_index=True, use_container_width=True)

        fig = px.bar(error_df, x="ETF", y="오차 %", title="자산별 목표 오차")
        fig.update_layout(height=320, margin=dict(l=10, r=10, t=45, b=10))
        st.plotly_chart(fig, use_container_width=True)


# -----------------------------
# Backtest
# -----------------------------
def render_mobile_strategy_rebalancing() -> None:
    st.subheader("Portfolio Rebalancing")
    strategy_name = st.segmented_control(
        "Strategy", ["VAA", "Inflation Compass", "Inflation Compass (퇴직연금)"], default="VAA",
        key="mobile_rebalance_strategy",
    )
    selected_etf = None
    pension_profile = False
    if strategy_name == "VAA":
        selected_etf = st.session_state.selected_etf
        if not selected_etf:
            st.warning("Run the VAA analysis first.")
            return
        targets = {
            "SPY": ALLOCATION.SPY_WEIGHT,
            "TLT": ALLOCATION.TLT_WEIGHT,
            "GLD": ALLOCATION.GLD_WEIGHT,
            "BIL": ALLOCATION.BIL_WEIGHT,
        }
        targets[selected_etf] = (
            targets.get(selected_etf, 0) + ALLOCATION.VAA_SELECTED_WEIGHT
        )
        holding_tickers = list(targets)
    else:
        pension_profile = strategy_name == RETIREMENT_PENSION_STRATEGY_NAME
        try:
            signal = get_mobile_inflation_signal(
                date.today(), profile="retirement_pension" if pension_profile else "default"
            )
        except Exception as exc:
            st.error(f"Inflation Compass signal failed: {exc}")
            return
        targets = signal.target_allocations
        allocation_map = RETIREMENT_PENSION_REGIME_ALLOCATIONS if pension_profile else REGIME_ALLOCATIONS
        holding_tickers = sorted({ticker for allocation in allocation_map.values() for ticker in allocation})
        st.caption(
            f"Signal date {signal.as_of.date()} | "
            f"growth={signal.growth_on}, inflation={signal.inflation_on}"
        )

    st.dataframe(
        pd.DataFrame(
            {"ETF": [retirement_pension_label(ticker) if pension_profile else ticker for ticker in targets],
                "Ticker": list(targets), "Target": [f"{value:.1%}" for value in targets.values()]}
        ),
        hide_index=True,
        use_container_width=True,
    )
    holdings = {
        ticker: st.number_input(
            f"{retirement_pension_label(ticker)} ({ticker}) shares" if pension_profile else f"{ticker} shares", min_value=0, value=0, step=1,
            key=f"mobile_{strategy_name}_{ticker}",
        )
        for ticker in holding_tickers
    }
    additional_cash = st.number_input(
        "Additional cash (원)" if pension_profile else "Additional cash ($)",
        min_value=0.0,
        value=0.0,
        step=10000.0 if pension_profile else 100.0,
        key="mobile_strategy_cash",
    )
    if st.button("Calculate Rebalancing", type="primary", use_container_width=True):
        with st.spinner("Calculating trades..."):
            portfolio = Portfolio.from_dict(holdings)
            st.session_state.mobile_strategy_rebalance_result = portfolio.calculate_rebalance(
                selected_etf=selected_etf,
                additional_cash=additional_cash,
                target_allocations=targets,
            )
    result = st.session_state.get("mobile_strategy_rebalance_result")
    if not result:
        return
    if "error" in result:
        st.error(result["error"])
        return
    currency = "₩" if pension_profile else "$"
    metric_card("Current value", currency + f"{result['current_value']:,.0f}")
    metric_card("Additional cash", currency + f"{result['additional_cash']:,.0f}")
    display_ticker = retirement_pension_label if pension_profile else lambda ticker: ticker
    rows = [
        {
            "ETF": display_ticker(ticker),
            "Ticker": ticker,
            "Action": transaction["action"],
            "Shares": transaction["shares"],
            "Price": f"{currency}{transaction['price']:,.2f}",
        }
        for ticker, transaction in result["transactions"].items()
    ]
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)
    else:
        st.success("No trades are required.")


def render_backtest_page() -> None:
    st.subheader("전략 백테스트")

    years = st.slider("기간(년)", min_value=5, max_value=20, value=15)
    strategies = st.multiselect(
        "전략 선택",
        options=["현재", "1개월 예측", "3개월 예측", "6개월 예측", "모멘텀 변화"],
        default=["현재", "1개월 예측", "모멘텀 변화"],
    )

    if st.button("백테스트 실행", type="primary", use_container_width=True):
        with st.spinner("백테스트 실행 중..."):
            try:
                st.session_state.backtest_results = run_backtest_cached(years, tuple(strategies))
            except Exception as e:
                st.error(f"백테스트 실패: {e}")
                return

    results = st.session_state.backtest_results
    if not results:
        st.info("전략과 기간을 선택한 뒤 백테스트를 실행하세요.")
        return

    summary_rows = []
    for name, result in results.items():
        summary_rows.append(
            {
                "전략": name,
                "최종 가치": f"${result.final_capital:,.0f}",
                "CAGR": f"{result.cagr:.1%}",
                "Sharpe": f"{result.sharpe_ratio:.2f}",
                "MDD": f"{result.max_drawdown:.1%}",
                "승률": f"{result.win_rate:.1%}",
            }
        )
    st.dataframe(pd.DataFrame(summary_rows), hide_index=True, use_container_width=True)

    fig = go.Figure()
    for name, result in results.items():
        fig.add_trace(go.Scatter(x=result.equity_curve.index, y=result.equity_curve.values, mode="lines", name=name))
    fig.update_layout(
        title="자본곡선 비교",
        height=420,
        margin=dict(l=10, r=10, t=45, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
    )
    st.plotly_chart(fig, use_container_width=True)


# -----------------------------
# Help
# -----------------------------
def render_mobile_comparison_page() -> None:
    st.subheader("Strategy Backtest Comparison")
    comparison_group = st.radio(
        "비교 그룹",
        ["전체 전략", "퇴직연금 장기 검증 (미국 ETF)", "퇴직연금 실전 (국내 ETF)"],
        horizontal=True,
        key="mobile_comparison_group",
    )
    is_long_term_pension = comparison_group == "퇴직연금 장기 검증 (미국 ETF)"
    is_domestic_pension = comparison_group == "퇴직연금 실전 (국내 ETF)"
    minimum = pd.Timestamp(BACKTEST.MIN_START_DATE).date()
    today = date.today()

    if is_domestic_pension:
        try:
            pension_minimum, pension_maximum = get_mobile_pension_backtest_window_cached(today)
        except Exception as exc:
            st.error(f"퇴직연금 ETF 공통 데이터 기간을 확인하지 못했습니다: {exc}")
            return
        minimum = max(minimum, pension_minimum)
        today = min(today, pension_maximum)
        st.caption(f"퇴직연금 공통 ETF 데이터 기간: {minimum} ~ {today}")
    elif is_long_term_pension:
        st.caption(f"미국 ETF 장기 검증 최소 시작일: {minimum} (T5YIE 기준)")
    else:
        st.caption(f"전체 전략 최소 시작일: {minimum}")

    if today <= minimum:
        st.error("선택 가능한 백테스트 기간이 충분하지 않습니다.")
        return

    available_years = max(1, int((today - minimum).days // 365))
    max_years = min(20, available_years)
    default_years = min(15, max_years)
    range_mode = st.radio(
        "기간 선택 방식",
        ["기간(년)", "직접 날짜"],
        horizontal=True,
        index=0,
        key="mobile_comparison_mode",
    )
    if range_mode == "기간(년)":
        if max_years == 1:
            st.info("선택 가능한 기간은 1년 이하입니다.")
            years = 1
        else:
            years = st.slider(
                "기간(년)",
                min_value=1,
                max_value=max_years,
                value=default_years,
                key="mobile_comparison_years",
            )
        start_date = max(minimum, today - timedelta(days=years * 365))
        end_date = today
    else:
        col1, col2 = st.columns(2)
        default_start = max(minimum, today - timedelta(days=default_years * 365))
        with col1:
            start_date = st.date_input(
                "시작일",
                value=default_start,
                min_value=minimum,
                max_value=today,
                key="mobile_comparison_start",
            )
        with col2:
            end_date = st.date_input(
                "종료일",
                value=today,
                min_value=minimum,
                max_value=today,
                key="mobile_comparison_end",
            )
    cost_pct = st.number_input(
        "거래비용(%)", min_value=0.0, max_value=5.0,
        value=BACKTEST.TRANSACTION_COST * 100, step=0.05,
        key="mobile_comparison_cost_pct",
    )
    st.caption(f"실제 비교 시작일: {start_date} | 종료일: {end_date}")
    if st.button("Run Backtest", type="primary", use_container_width=True):
        with st.spinner("Running the common daily backtest..."):
            try:
                runner = (
                    run_mobile_pension_comparison_cached if is_domestic_pension
                    else run_mobile_pension_long_term_comparison_cached if is_long_term_pension
                    else run_mobile_comparison_cached
                )
                st.session_state.mobile_comparison_results = runner(
                    start_date, end_date, cost_pct / 100
                )
                st.session_state.mobile_comparison_group_result = comparison_group
            except Exception as exc:
                st.error(f"Backtest failed: {exc}")
                return
    results = st.session_state.get("mobile_comparison_results")
    if not results or st.session_state.get("mobile_comparison_group_result") != comparison_group:
        st.info("Select a period and run the backtest.")
        return

    summary = pd.DataFrame(
        [
            {
                "Strategy": name,
                "CAGR": result.cagr,
                "Volatility": result.volatility,
                "Sharpe": result.sharpe_ratio,
                "MaxDD": result.max_drawdown,
                "End equity": result.end_equity,
            }
            for name, result in results.items()
        ]
    ).set_index("Strategy")
    domestic_pension_comparison = "KODEX 미국S&P500 70/30" in results
    end_equity_prefix = "₩" if domestic_pension_comparison else "$"
    st.dataframe(
        summary.style.format(
            {
                "CAGR": "{:.2%}", "Volatility": "{:.2%}", "Sharpe": "{:.2f}",
                "MaxDD": "{:.2%}", "End equity": end_equity_prefix + "{:.2f}",
            }
        ),
        use_container_width=True,
    )

    colors = {"VAA": "#2176AE", "Inflation Compass": "#BB6B2C", "SPY": "#495867", "Inflation Compass (퇴직연금)": "#BB6B2C", "KODEX 미국S&P500 70/30": "#495867"}
    figure = make_subplots(
        rows=2, cols=1, shared_xaxes=True, row_heights=[0.62, 0.38],
        vertical_spacing=0.09,
        subplot_titles=("Growth of 1원" if domestic_pension_comparison else "Growth of $1", "Drawdown (%)"),
    )
    for name, result in results.items():
        color = colors.get(name, "#BB6B2C" if "Inflation Compass" in name else "#495867")
        figure.add_trace(
            go.Scatter(
                x=result.equity_curve.index, y=result.equity_curve,
                name=name, line={"color": color, "width": 2}
            ),
            row=1, col=1,
        )
        drawdown = result.equity_curve / result.equity_curve.cummax() - 1
        figure.add_trace(
            go.Scatter(
                x=drawdown.index, y=drawdown * 100, name=name,
                showlegend=False, line={"color": color, "width": 1.3}
                , fill="tozeroy",
                fillcolor=f"rgba({int(color[1:3],16)},{int(color[3:5],16)},{int(color[5:7],16)},0.18)",
            ),
            row=2, col=1,
        )
    figure.update_yaxes(type="log", row=1, col=1)
    figure.update_layout(
        height=600, hovermode="x unified",
        legend={"orientation": "h", "y": 1.12},
        margin={"l": 5, "r": 5, "t": 75, "b": 5},
    )
    st.plotly_chart(figure, use_container_width=True)


def render_help_page() -> None:
    st.subheader("모바일 UI 변경 포인트")
    st.write("- 사이드바 중심 구조를 제거하고 상단 메뉴로 변경")
    st.write("- 입력 폼을 2열보다 세로 배치로 단순화")
    st.write("- 상세 표는 expander 안으로 넣어 화면을 덜 복잡하게 구성")
    st.write("- 핵심 결과는 metric 카드로 먼저 보여주도록 정리")
    st.write("- 차트 높이와 여백을 줄여 iPhone 화면에 맞게 조정")
    st.caption("이 파일을 기존 streamlit_app.py와 별도로 두고 모바일 전용으로 테스트하면 됩니다.")


# -----------------------------
# Router
# -----------------------------
if page == "홈":
    render_home()
elif page == "VAA 분석":
    render_vaa_page()
elif page == "리밸런싱":
    render_mobile_strategy_rebalancing()
elif page == "백테스트":
    render_mobile_comparison_page()
else:
    render_help_page()
