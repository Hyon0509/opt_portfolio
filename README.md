# 옵트 포트폴리오 관리 시스템

VAA 기반 포트폴리오 관리와 백테스트, 그리고 Inflation Compass 비교 분석을 함께 제공하는 프로젝트입니다.

## 개요

- VAA( Vigilant Asset Allocation ) 기반 전략 분석
- VAA의 동적 ETF 선택과 Sharpe Ratio 기반 비중 최적화
- Inflation Compass 전략 이식 및 비교 백테스트
- 추가 투자금이 있는 리밸런싱 지원
- Streamlit 웹 UI와 모바일 UI 제공

## 주요 기능

### 1. VAA 동적 ETF 선택

매월 고정된 ETF를 쓰는 대신, 모멘텀 계산 결과에 따라 공격 자산 또는 방어 자산 중에서 가장 적합한 ETF를 선택합니다.

```python
from src.opt_portfolio.analysis.backtest import BacktestEngine

engine = BacktestEngine()
result = engine.run_dynamic_vaa_backtest(years=15)

print(result.get_selection_summary())
```

핵심 특징:

- 매월 리밸런싱 시점에 동적으로 ETF 선택
- 공격/방어 국면을 구분해 방어적으로 전환
- 선택된 ETF의 분포를 추적 가능

### 2. Sharpe Ratio 기반 비중 최적화

VAA 선택 자산과 코어 자산의 비중을 조합해서 Sharpe Ratio가 가장 좋은 비중을 탐색합니다.

```python
from src.opt_portfolio.analysis.backtest import BacktestEngine

engine = BacktestEngine()
result, optimization = engine.run_optimized_backtest(years=15)

print(optimization.get_summary())
```

핵심 특징:

- 그리드 탐색 기반 최적화
- Sharpe Ratio, CAGR, 변동성, Max Drawdown 비교
- 사용자 정의 비중도 적용 가능

### 3. 사용자 정의 비중 설정

`AllocationConfig`를 통해 기본 비중을 변경할 수 있습니다.

```python
from src.opt_portfolio.config import AllocationConfig

config = AllocationConfig.from_weights(
    vaa=0.45,
    spy=0.15,
    tlt=0.15,
    gld=0.15,
    bil=0.10,
)

assert config.validate()
```

핵심 특징:

- 비중 합계 자동 검증
- VAA 선택 비중과 코어 비중을 함께 관리
- UI와 CLI에서 동일한 설정 구조 사용

### 4. Inflation Compass 전략 비교 백테스트

원본 `inflation_compass` 프로젝트의 전략을 현재 `opt_portfolio` 구조로 옮겨와서, VAA와 함께 비교할 수 있도록 추가했습니다.

비교 대상:

- VAA
- Inflation Compass
- SPY buy-and-hold

```python
from src.opt_portfolio.analysis.comparison import StrategyComparisonBacktest

engine = StrategyComparisonBacktest(transaction_cost=0.001)
results = engine.run("2003-03-31", "2026-08-18")

for name, result in results.items():
    print(name)
    print(result.cagr, result.volatility, result.sharpe_ratio, result.max_drawdown, result.end_equity)
```

핵심 특징:

- 공통 일간 수익률 경로로 세 전략을 같은 조건에서 비교
- 표에는 CAGR, Volatility, Sharpe ratio, Max drawdown, End equity($1 start) 포함
- 그래프에는 Growth of $1와 Drawdown(%) 비교 표시
- T5YIE 가용 시점 때문에 백테스트 시작일은 `2003-03-31` 이상으로 제한

### 5. 추가 투자금 포함 리밸런싱

기존 포트폴리오에 추가 투자금이 들어왔을 때도 목표 비중에 맞춰 리밸런싱할 수 있습니다.

```python
from src.opt_portfolio.core.portfolio import Portfolio

portfolio = Portfolio.from_dict({"XLE": 10, "SPY": 5})

recommendation = portfolio.calculate_rebalance(
    selected_etf="SPY",
    additional_cash=1000,
)
```

Inflation Compass용 커스텀 목표 비중도 그대로 전달할 수 있습니다.

```python
recommendation = portfolio.calculate_rebalance(
    additional_cash=1000,
    target_allocations={"XLP": 0.5, "IEF": 0.5},
)
```

핵심 특징:

- 기존 보유분과 추가 투자금을 함께 고려
- 매수/매도 내역과 남은 현금까지 계산
- VAA와 Inflation Compass 모두 같은 리밸런싱 엔진 사용

## 프로젝트 구조

- `src/opt_portfolio/analysis/`
  - 백테스트, 비교 분석, 최적화, 리스크 지표
- `src/opt_portfolio/core/`
  - 포트폴리오, 포지션, 캐시
- `src/opt_portfolio/strategies/`
  - VAA, Momentum, OU Forecast, Inflation Compass
- `src/opt_portfolio/ui/`
  - 데스크톱 및 모바일 Streamlit UI
- `tests/`
  - 설정, 전략, 리밸런싱 검증 테스트

## 설치

```bash
pip install -r requirements.txt
```

패키지 형태로 설치하려면:

```bash
pip install -e .
```

## 실행 방법

웹 UI 실행:

```bash
python run.py --web
```

모바일 UI 실행:

```bash
python run.py --mobile-web
```

CLI 실행:

```bash
python run.py --cli
```

직접 메뉴 실행:

```bash
python run.py
```

## 백테스트 결과 확인

이번 업데이트로 UI에서 아래 내용을 바로 볼 수 있습니다.

- VAA / Inflation Compass / SPY 성과 비교 표
- Growth of $1 비교 그래프
- Drawdown(%) 비교 그래프
- VAA와 Inflation Compass 리밸런싱 결과

## 검증

현재 코드베이스는 다음으로 검증했습니다.

- `python -m compileall src tests`
- `python -m pytest`
- 원본 Inflation Compass 구현과의 신호, 포지션, 일간 수익률 일치 비교

특히 Inflation Compass는 원본 프로젝트와 동일하게 동작하도록 맞췄고, 실제 데이터 기준으로 신호와 일간 수익률 경로가 완전히 일치하는 것을 확인했습니다.

## 참고 사항

- 데이터는 Yahoo Finance와 FRED를 사용합니다.
- `T5YIE` 때문에 비교 백테스트는 `2003-03-31` 이전으로 시작할 수 없습니다.
- SPY는 기준선인 buy-and-hold 전략으로 사용합니다.
