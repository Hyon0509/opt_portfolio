# 옵트 포트폴리오 관리 시스템

VAA 기반 포트폴리오 관리, Sharpe Ratio 최적화, 전략 비교 백테스트, 추가 투자금 리밸런싱을 함께 제공하는 프로젝트입니다. 현재는 기존 `opt_portfolio` 구조 안에서 `inflation_compass` 전략까지 함께 운용하고, VAA / Inflation Compass / SPY buy-and-hold를 같은 조건에서 비교할 수 있습니다.

## 개요

- VAA(Vigilant Asset Allocation) 기반 전략 분석
- VAA의 동적 ETF 선택과 Sharpe Ratio 기반 비중 최적화
- Inflation Compass 전략 이식 및 비교 백테스트
- 추가 투자금이 있는 리밸런싱 지원
- Streamlit 웹 UI와 모바일 UI 제공
- 기간 슬라이더와 직접 날짜 입력을 모두 지원하는 백테스트 UI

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
    print(
        result.cagr,
        result.volatility,
        result.sharpe_ratio,
        result.max_drawdown,
        result.end_equity,
    )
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
- Inflation Compass와 퇴직연금 프로파일도 `Portfolio.calculate_rebalance()`의 추가 납입금 로직을 그대로 사용
- 현재 보유 종목과 목표 종목 가격은 한 번만 조회하도록 정리해 불필요한 중복 네트워크 호출 제거
- VAA 선택 ETF와 코어 자산이 겹치면 비중을 덮어쓰지 않고 합산

### 6. 백테스트 기간 선택과 거래비용 UI

전략 비교 백테스트 UI는 기존 사용성을 유지하면서 입력 방식을 확장했습니다.

핵심 특징:

- `기간(년)` 막대그래프/슬라이더 방식 유지
- `직접 날짜` 선택 모드 추가
- 거래비용은 `bp` 대신 `%`로 입력
- 예를 들어 `20bp`는 `0.2%`이므로 UI에서는 `0.2`로 입력하면 됨
- Drawdown 그래프는 기존처럼 fill 영역 스타일 유지

## 프로젝트 구조

실제 코드 기준의 현재 구조는 아래와 같습니다.

```text
opt_portfolio/
├─ src/opt_portfolio/
│  ├─ __init__.py
│  ├─ config.py
│  ├─ analysis/
│  │  ├─ __init__.py
│  │  ├─ backtest.py
│  │  ├─ comparison.py
│  │  ├─ optimizer.py
│  │  ├─ performance.py
│  │  └─ risk.py
│  ├─ core/
│  │  ├─ __init__.py
│  │  ├─ cache.py
│  │  └─ portfolio.py
│  ├─ strategies/
│  │  ├─ __init__.py
│  │  ├─ inflation_compass.py
│  │  ├─ momentum.py
│  │  ├─ ou_process.py
│  │  └─ vaa.py
│  ├─ ui/
│  │  ├─ __init__.py
│  │  ├─ cli.py
│  │  ├─ mobile_streamlit_app.py
│  │  └─ streamlit_app.py
│  └─ utils/
│     ├─ __init__.py
│     ├─ helpers.py
│     └─ visualization.py
├─ tests/
│  ├─ test_config.py
│  └─ test_inflation_compass.py
├─ data_cache.py
├─ run.py
├─ README.md
├─ requirements.txt
├─ pyproject.toml
└─ uv.lock
```

## 핵심 코드 설명

아래는 기능별로 실제 동작을 책임지는 핵심 코드와 역할입니다.

### `src/opt_portfolio/config.py`

이 프로젝트의 공통 설정 진입점입니다.

- 자산군 티커와 기본 비중 설정을 관리합니다.
- `AllocationConfig`가 사용자 정의 비중 검증을 담당합니다.
- 비교 백테스트 최소 시작일을 `BACKTEST.MIN_START_DATE = "2003-03-31"`로 고정해 T5YIE 데이터 제약을 일관되게 처리합니다.
- UI, 백테스트, 리밸런싱 로직이 같은 설정값을 바라보도록 연결해 줍니다.

### `src/opt_portfolio/core/cache.py`

시장 데이터와 매크로 데이터를 모으는 데이터 접근 계층입니다.

- Yahoo Finance 가격 데이터를 캐시해서 반복 조회 비용을 줄입니다.
- `macro_data` 테이블을 통해 FRED 매크로 시계열도 함께 저장합니다.
- `get_fred_series()`가 `T5YIE` 같은 매크로 데이터를 가져오고 재사용합니다.
- 전략 코드가 데이터 수집 방식 자체를 몰라도 되도록 인터페이스를 분리해 줍니다.

### `src/opt_portfolio/strategies/vaa.py`

기존 VAA 전략의 핵심 판단 로직이 들어 있습니다.

- 공격 자산과 방어 자산의 모멘텀을 계산합니다.
- 리스크 온/오프 국면을 구분합니다.
- 해당 월에 어떤 ETF를 선택할지 결정합니다.
- 이 선택 결과가 백테스트 엔진과 리밸런싱 UI의 공통 입력으로 사용됩니다.

### `src/opt_portfolio/strategies/inflation_compass.py`

이번 확장에서 가장 중요한 신규 전략 모듈입니다.

- `INFLATION_COMPASS_TICKERS`, `POSITIVE_BASKET`, `NEGATIVE_BASKET`, `REGIME_ALLOCATIONS`로 전략 자산군과 국면별 목표 비중을 정의합니다.
- `rolling_slope()`가 인플레이션 기대치의 방향성을 계산합니다.
- `compute_inflation_compass_signals()`가 가격 데이터와 `T5YIE`를 결합해서 월별 신호를 생성합니다.
- `month_end_dates()`가 월말 리밸런싱 기준일을 만듭니다.
- `InflationCompassStrategy.select()`가 특정 시점의 목표 비중을 반환해 백테스트와 리밸런싱 양쪽에서 같은 전략 판단을 쓰게 합니다.

핵심 포인트:

- 원본 `inflation_compass` 프로젝트와 신호/포지션/일간 수익률 경로가 같도록 맞춘 구현입니다.
- 단순 ETF 1종 선택이 아니라, 국면에 따라 다중 자산 목표 비중을 반환합니다.

### `src/opt_portfolio/core/portfolio.py`

실제 리밸런싱 계산을 담당하는 포트폴리오 엔진입니다.

- 현재 보유 자산, 가격, 현금 기준으로 목표 비중에 맞춘 주문 수량을 계산합니다.
- `calculate_rebalance(selected_etf=None, additional_cash=0.0, target_allocations=None)`가 핵심 진입점입니다.
- `selected_etf`는 VAA용 단일 선택 자산 반영에 사용됩니다.
- `target_allocations`는 Inflation Compass처럼 다중 자산 목표 비중 전략에 사용됩니다.
- `additional_cash`를 반영해 추가 입금이 있는 경우에도 새 목표 비중으로 자연스럽게 맞춥니다.
- 가격 조회는 기존 보유 자산과 목표 자산을 합쳐 한 번만 수행해, 전략 포트폴리오 화면의 대기 시간을 줄였습니다.

핵심 포인트:

- 기존 `opt_portfolio`에 있던 추가금 리밸런싱 기능을 Inflation Compass까지 확장한 위치입니다.
- VAA 선택 자산이 코어 자산과 중복될 때 기존 비중을 덮어쓰지 않고 합산해서 목표 비중 왜곡을 막습니다.

### `src/opt_portfolio/analysis/backtest.py`

기존 VAA 백테스트 흐름을 담당합니다.

- 동적 VAA 선택 전략의 기간별 백테스트를 실행합니다.
- 최적화 전/후 포트폴리오 성과를 계산합니다.
- 선택 ETF 이력과 성과 요약을 만들어 UI와 CLI에 전달합니다.

### `src/opt_portfolio/analysis/comparison.py`

전략 비교 백테스트 전용 엔진입니다.

- `StrategyComparisonBacktest`가 VAA / Inflation Compass / SPY를 같은 날짜 구간에서 비교합니다.
- `ComparisonResult`가 CAGR, Volatility, Sharpe ratio, Max drawdown, End equity를 묶어서 제공합니다.
- 전략별 월간 선택 결과를 일간 수익률 경로로 정렬해 공정하게 비교합니다.
- 첫 포지션 진입일의 수익률을 `0`으로 처리해 초기 진입 왜곡을 줄였습니다.
- 연환산 기간은 `len(returns) / 252` 기준으로 계산해 원본 Inflation Compass 구현과 맞췄습니다.

핵심 포인트:

- 세 전략을 각각 따로 계산한 뒤 숫자만 모으는 방식이 아니라, 공통 일간 시계열 위에서 비교합니다.
- 표와 그래프에 필요한 지표/시계열을 한 번에 제공하므로 UI 코드가 단순해집니다.

### `src/opt_portfolio/ui/streamlit_app.py`

데스크톱 웹 UI의 핵심 화면 로직입니다.

- VAA 리밸런싱, 사용자 정의 비중, 최적화 결과 표시를 담당합니다.
- Inflation Compass 전략 포트폴리오와 비교 백테스트 UI를 추가했습니다.
- 기간 선택은 `기간(년)`과 `직접 날짜` 두 모드를 모두 지원합니다.
- 거래비용 입력을 `%` 기준으로 바꾸고 내부 계산에서는 적절히 환산합니다.
- 비교 표, Growth of $1 그래프, Drawdown fill 그래프를 렌더링합니다.
- Inflation Compass 신호 계산은 `st.cache_data`로 캐시해 화면 재실행 때 동일한 기준일 요청을 반복 계산하지 않습니다.
- `Inflation Compass (퇴직연금)`을 고르면 한국 ETF 상품명과 원화 금액 체계로 자동 전환됩니다.

핵심 포인트:

- 기존 UI 흐름은 유지하면서 전략 비교 기능만 자연스럽게 확장한 위치입니다.
- 사용자가 보기 쉬운 입력 형식과 분석 결과를 연결하는 프레젠테이션 계층입니다.

### `src/opt_portfolio/ui/mobile_streamlit_app.py`

모바일 화면에 맞춘 경량 UI입니다.

- 데스크톱 UI와 같은 전략 기능을 모바일 레이아웃으로 제공합니다.
- 기간 선택, 거래비용 %, 전략 비교 표/그래프를 동일하게 지원합니다.
- 모바일 리밸런싱 화면도 Inflation Compass 신호를 캐시해 반복 로딩을 줄였습니다.
- 퇴직연금 프로파일에서는 한국 ETF 이름과 원화 금액을 동일하게 표시합니다.
- 기능 차이를 두기보다 화면 배치만 단순화해서 유지보수 포인트를 줄이는 역할을 합니다.

### `tests/test_inflation_compass.py`

신규 전략 검증의 핵심 테스트 파일입니다.

- Inflation Compass 신호 생성 결과를 검증합니다.
- 목표 비중/포지션 흐름이 기대값과 맞는지 확인합니다.
- 비교 백테스트 엔진과 연결될 때도 핵심 계산이 깨지지 않는지 확인합니다.

### `tests/test_config.py`

설정 계층의 안전장치입니다.

- 비중 설정 검증이 의도대로 동작하는지 확인합니다.
- 설정 변경이 다른 기능에 연쇄 오류를 만들지 않도록 기본 제약을 점검합니다.

## 실행 방법

설치:

```bash
pip install -r requirements.txt
```

패키지 형태 설치:

```bash
pip install -e .
```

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

### Docker 실행

```bash
docker compose up -d --build
```

브라우저에서 http://localhost:9501 접속 (nginx 리버스 프록시 → Streamlit).
DuckDB 캐시는 `portfolio_data` 볼륨에 저장됩니다.

### NAS 배포 (Synology)

NAS에 리포지토리를 clone해 두고 SSH에서 `scripts/nas.sh`로 관리합니다.

```bash
# NAS에 SSH 접속 후, 리포지토리 폴더에서:
git pull                   # 소스 업데이트
./scripts/nas.sh update    # 재빌드 + 재시작
./scripts/nas.sh status    # 상태 확인
./scripts/nas.sh logs      # 로그 보기
```

시장 데이터 캐시(DuckDB)는 yfinance로 다시 채워지므로 백업 명령은 두지 않았습니다.

## UI에서 확인할 수 있는 항목

- VAA / Inflation Compass / SPY 성과 비교 표
- CAGR, Volatility, Sharpe ratio, Max drawdown, End equity($1 start)
- Growth of $1 비교 그래프
- Drawdown(%) fill 비교 그래프
- VAA와 Inflation Compass 리밸런싱 결과
- Inflation Compass (퇴직연금) 리밸런싱 결과와 한국 ETF 상품명 표시
- 퇴직연금 프로파일 원화 입력/결과 표시
- 기간 슬라이더 또는 직접 날짜 선택

## 검증

현재 코드베이스는 다음으로 검증했습니다.

- `python -m compileall src tests`
- `python -m pytest`
- `Portfolio.calculate_rebalance()`가 커스텀 목표 비중 리밸런싱에서 가격을 한 번만 조회하는 테스트 추가
- 원본 Inflation Compass 구현과의 신호, 포지션, 일간 수익률 일치 비교

특히 Inflation Compass는 원본 프로젝트와 동일하게 동작하도록 맞췄고, 실제 데이터 기준으로 신호와 일간 수익률 경로가 완전히 일치하는 것을 확인했습니다.

## 참고 사항

- 데이터는 Yahoo Finance와 FRED를 사용합니다.
- `T5YIE` 때문에 비교 백테스트는 `2003-03-31` 이전으로 시작할 수 없습니다.
- SPY는 기준선인 buy-and-hold 전략으로 사용합니다.
- 거래비용 UI 입력값은 `%` 기준이며, `0.2`는 `0.2%`를 의미합니다.

### 7. 퇴직연금용 Inflation Compass

퇴직연금 계좌의 위험자산 70%, 안전자산 30% 제약에 맞춘 `Inflation Compass (퇴직연금)` 프로파일을 리밸런싱 화면에 추가했습니다. 기존 미국 ETF 기반 Inflation Compass 백테스트는 비교 가능성과 기존 기능을 위해 유지하고, 퇴직연금 프로파일은 실제 주문 대상 국내 KODEX ETF로 목표 비중을 변환합니다.

| 원본 국면 자산 | 퇴직연금 대체 ETF | 목표 비중 |
|---|---|---:|
| XLK | KODEX 미국S&P500테크놀로지 (`463680.KS`) | 70% |
| XLU | KODEX 미국S&P500유틸리티 (`463640.KS`) | 70% |
| XLE | KODEX 미국S&P500에너지(합성) (`218420.KS`) | 70% |
| XLP | KODEX 미국S&P500필수소비재 (`453630.KS`) | 50% |
| IEF | KODEX 미국10년국채액티브(H) (`0091C0.KS`) | 국면별 30% 또는 50% |

XLK, XLU, XLE 국면은 각 대체 ETF 70%와 안전자산 30%로 구성합니다. XLP+IEF 국면은 필수소비재 50%와 안전자산 50%로 구성합니다. 따라서 모든 프로파일 목표 비중의 합은 100%이며, 기존 `Portfolio.calculate_rebalance(..., additional_cash=...)`가 추가 납입금까지 포함해 같은 목표 비중으로 계산합니다.

웹과 모바일 UI의 리밸런싱 화면에서 `Inflation Compass (퇴직연금)`을 선택하면 현재 국면, 국내 ETF 상품명, 종목코드, 목표 비중을 확인할 수 있습니다. 가격 조회에는 KRX 종목코드 뒤에 `.KS`를 붙인 yfinance 심볼을 사용합니다.
퇴직연금 프로파일은 국내 상장 ETF를 실제 매매 대상으로 보기 때문에 리밸런싱 입력값, 거래 금액, 남은 현금, 포트폴리오 가치도 모두 원화(`₩`) 기준으로 표시합니다.

### 8. 퇴직연금 전용 비교 백테스트

퇴직연금 비교에서는 미국 ETF 전략을 섞지 않고 국내 ETF끼리만 비교합니다. Inflation Compass 신호는 기존 T5YIE 기반 국면 판정을 사용하고, 실제 수익률은 국내 대체 ETF로 계산합니다.

- `Inflation Compass (퇴직연금)`: 국면별 70% 위험자산 + 30% `0091C0.KS`, XLP+IEF 국면은 `453630.KS` 50% + `0091C0.KS` 50%
- `KODEX 미국S&P500 70/30`: `379800.KS` 70% + `0091C0.KS` 30%
- 두 전략 모두 매월 말 목표 비중으로 리밸런싱하며 거래비용을 반영
- 국내 ETF 데이터가 동시에 존재하는 겹치는 구간만 결과에 포함
- 퇴직연금 비교의 실제 최소 시작일은 `379800.KS`, `463680.KS`, `463640.KS`, `218420.KS`, `453630.KS`, `0091C0.KS` 중 가장 늦게 시작한 가격 데이터 기준으로 자동 결정
- UI의 기간 슬라이더 최대값과 직접 날짜 입력 범위도 이 공통 데이터 창에 맞춰 자동 제한
- 선택 가능한 기간이 1년 이하인 경우에도 슬라이더 오류가 나지 않도록 별도 처리
- 전체 전략 비교 시작일은 기존과 같이 `2003-03-31` 이상으로 제한

웹/모바일 비교 화면의 `퇴직연금 전략` 그룹에서 이 비교를 실행할 수 있습니다.

### 9. 퇴직연금 장기 검증 (미국 ETF)

국내 ETF는 상장 이력이 짧아 실제 운용용 백테스트 기간이 제한됩니다. 이를 보완하기 위해, UI의 퇴직연금 장기 검증 (미국 ETF) 그룹은 동일한 퇴직연금 비중 제약을 미국 ETF로 재현해 2003-03-31부터 장기 검증합니다. 신호는 기존 Inflation Compass와 동일하게 SPY 200일 이동평균 및 T5YIE를 사용합니다.

| 국면 | 장기 검증 포트폴리오 |
|---|---|
| 성장 + / 인플레이션 + | XLE 70% + IEF 30% |
| 성장 + / 인플레이션 - | XLK 70% + IEF 30% |
| 성장 - / 인플레이션 + | XLU 70% + IEF 30% |
| 성장 - / 인플레이션 - | XLP 50% + IEF 50% |

- 비교 벤치마크 SPY / IEF 70/30은 SPY 70%와 IEF 30%를 매월 말 목표 비중으로 리밸런싱합니다.
- 전략과 벤치마크 모두 월별 리밸런싱 및 거래비용을 동일하게 반영합니다.
- 퇴직연금 실전 (국내 ETF) 그룹은 기존 KODEX 대체 ETF와 KODEX 미국S&P500 70/30 벤치마크를 유지하며, 국내 ETF의 공통 가격 데이터 구간만 사용합니다.
- 두 퇴직연금 비교는 UI에서 별도 그룹으로 표시되어 장기 검증 결과와 실제 운용 가능 구간을 혼동하지 않습니다.
