# 아키텍처 — 풍력터빈 RUL 예측 (파티클 필터)

이 문서는 본 프로젝트의 고수준 아키텍처(주요 컴포넌트, 프론트엔드와 백엔드
사이의 요청/데이터 흐름, 그리고 영속성 모델)를 설명합니다.

다이어그램은 [Mermaid](https://mermaid.js.org/) 문법으로 작성되어 GitHub와
대부분의 마크다운 뷰어에서 그대로 렌더링됩니다.

---

## 1. 시스템 개요

본 프로젝트는 시뮬레이션된 센서 데이터를 입력으로 받아 **파티클 필터**(기본,
적응형, 다중 모델)를 사용해 풍력터빈의 **잔여 수명(Remaining Useful Life,
RUL)** 을 추정하는 풀스택 애플리케이션입니다.

3개 계층으로 구성됩니다.

| 계층 | 스택 | 책임 |
|------|------|------|
| 프론트엔드 | Vue 3 + TypeScript + Pinia + Vue Router + ECharts + Tailwind | 실험 설정, 동기/스트리밍 실행, 결과 시각화 및 비교 |
| 백엔드 API | FastAPI + Pydantic v2 + ORJSONResponse + GZip | REST 및 NDJSON 스트리밍 엔드포인트, 요청 검증, 실험 영속화 |
| 도메인/연산 | NumPy / pandas / scikit-learn / matplotlib | 센서 시뮬레이션, 전처리, 파티클 필터, 평가 |
| 저장소 | SQLite (WAL 모드, raw `sqlite3`) | 과거 실험 아카이브(설정 + 결과 + 인덱싱된 메트릭) |

```mermaid
flowchart LR
    subgraph Browser["브라우저 (Vue 3 SPA)"]
        UI[뷰 & 컴포넌트]
        Stores[Pinia 스토어]
        ApiClient[API 클라이언트 - axios + fetch]
    end

    subgraph Server["FastAPI 애플리케이션"]
        Routes[api/routes.py]
        Schemas[api/schemas.py - Pydantic v2]
        PredSvc[services/predictor_service.py]
        StreamSvc[services/stream_service.py]
        Repo[repositories/experiments.py]
    end

    subgraph Domain["도메인/연산 계층"]
        Predictor[RULPredictor]
        Loader[WindTurbineDataLoader]
        PF[ParticleFilterRUL / Adaptive / MultiModel]
        Eval[PerformanceEvaluator]
    end

    DB[(SQLite\nbackend/data/experiments.db)]

    UI --> Stores --> ApiClient
    ApiClient -->|HTTP / NDJSON| Routes
    Routes --> Schemas
    Routes --> PredSvc
    Routes --> StreamSvc
    Routes --> Repo
    PredSvc --> Predictor
    StreamSvc --> Predictor
    Predictor --> Loader
    Predictor --> PF
    Predictor --> Eval
    Repo --> DB
```

---

## 2. 저장소 레이아웃

```
wind_turbine_rul_prediction_particle_filter/
├── backend/
│   ├── app/                       # FastAPI 애플리케이션 패키지
│   │   ├── main.py                # create_app() — 미들웨어, 라우터, /health
│   │   ├── db.py                  # SQLite 연결 + 스키마
│   │   ├── api/
│   │   │   ├── routes.py          # REST + 스트리밍 엔드포인트
│   │   │   └── schemas.py         # Pydantic 요청/응답 모델
│   │   ├── services/
│   │   │   ├── predictor_service.py  # 동기 오케스트레이션
│   │   │   └── stream_service.py     # 비동기 NDJSON 스트리밍
│   │   ├── repositories/
│   │   │   └── experiments.py     # SQLite 영속화
│   │   └── core/
│   │       ├── paths.py           # ./results, ./models, db 경로 등 정리
│   │       └── json_utils.py      # NaN/Inf 안전 JSON 직렬화
│   ├── particle_filter.py         # ParticleFilterRUL, Adaptive, MultiModel
│   ├── rul_predictor.py           # RULPredictor (고수준 오케스트레이터)
│   ├── data_loader.py             # WindTurbineDataLoader (시뮬레이터 + HI)
│   ├── evaluation.py              # PerformanceEvaluator, ComparativeAnalyzer
│   ├── config.py                  # 데이터클래스 설정 (Filter, Degradation…)
│   ├── utils.py                   # set_global_seed
│   ├── main.py                    # 단독 실행 CLI 엔트리 포인트
│   ├── tests/                     # Pytest 테스트
│   ├── data/                      # SQLite db 파일 위치
│   ├── models/  reports/  results/  figures/  logs/
│   └── requirements*.txt
├── frontend/
│   ├── src/
│   │   ├── main.ts  App.vue  echarts-setup.ts
│   │   ├── router/index.ts
│   │   ├── api/                   # client.ts, experiments.ts, meta.ts, stream.ts, types.ts
│   │   ├── stores/                # useCatalogStore.ts, useExperimentStore.ts
│   │   ├── views/                 # ExperimentRunner.vue, ComparisonView.vue
│   │   └── components/
│   │       ├── forms/             # FilterConfigForm.vue
│   │       ├── charts/            # HealthIndexChart, RulPredictionChart, ComparisonChart
│   │       ├── layout/            # TopNav.vue
│   │       └── MetricsComparisonTable.vue
│   ├── package.json  vite.config.ts  tailwind.config.js  tsconfig.json
└── docs/                          # ← 본 문서가 위치한 폴더
```

---

## 3. 백엔드 아키텍처

### 3.1 계층화 설계

백엔드는 전형적인 **라우트 → 서비스 → 도메인 → 리포지토리** 계층 구조를
따릅니다. 연산이 무거운 도메인 계층(`particle_filter.py`,
`rul_predictor.py`, `data_loader.py`, `evaluation.py`)은 HTTP 계층과
독립적이며, `backend/main.py`에 있는 단독 CLI에서도 그대로 재사용됩니다.

```mermaid
flowchart TB
    subgraph HTTP["HTTP 계층 (app/)"]
        R[api/routes.py]
        S[api/schemas.py]
    end
    subgraph Service["서비스 계층"]
        PS[services/predictor_service.py]
        SS[services/stream_service.py]
    end
    subgraph DomainLayer["도메인/연산 계층 (backend/*.py)"]
        RP[rul_predictor.RULPredictor]
        PFs["particle_filter.*\n(Basic / Adaptive / MultiModel)"]
        DL[data_loader.WindTurbineDataLoader]
        EV[evaluation.PerformanceEvaluator]
    end
    subgraph Persistence["영속성 계층"]
        ER[repositories/experiments.py]
        DB[(SQLite)]
    end

    R --> S
    R --> PS
    R --> SS
    R --> ER
    PS --> RP
    SS --> RP
    RP --> DL
    RP --> PFs
    RP --> EV
    ER --> DB
```

### 3.2 FastAPI 앱 와이어링 (`backend/app/main.py`)

`create_app()` 함수가 `FastAPI` 싱글톤 인스턴스를 구성합니다.

- 기본 응답 클래스: `ORJSONResponse` (NaN 허용, 빠른 JSON 직렬화)
- 미들웨어: `CORSMiddleware` (Vite 개발 서버 `http://localhost:5173` 허용),
  `GZipMiddleware`
- `matplotlib`을 `Agg` 백엔드로 강제 설정해 도메인 코드를 헤드리스 환경에서도
  안전하게 동작시킴
- API 라우터(`backend/app/api/routes.py`) 마운트
- `GET /health` 라이브니스 프로브 등록

### 3.3 REST + 스트리밍 인터페이스 (`backend/app/api/routes.py`)

| 메서드 | 경로 | 핸들러 | 목적 |
|--------|------|--------|------|
| GET    | `/api/meta/filters`         | `get_meta`              | 필터 카탈로그(기본값) + 지원되는 열화/관측 모델 |
| POST   | `/api/experiments`          | `create_experiment`     | 실험을 동기 실행하고 영속화 후 `ExperimentResult` 반환 |
| POST   | `/api/experiments/stream`   | `create_experiment_stream` | **NDJSON** 진행 스트림으로 실험 실행 (basic/adaptive 전용) |
| GET    | `/api/experiments`          | `list_experiments`      | `ExperimentSummary` 목록 반환 (최신순, 기본 `limit=200`) |
| GET    | `/api/experiments/{id}`     | `get_experiment`        | 전체 `ExperimentResult` 조회 |
| DELETE | `/api/experiments/{id}`     | `delete_experiment`     | 실험 1건 삭제 (204) |
| DELETE | `/api/experiments`          | `delete_all_experiments`| 전체 실험 삭제 (204) |
| GET    | `/health`                   | (`app/main.py`에서)     | 라이브니스 프로브 |

스트리밍 엔드포인트는 SSE 대신 **POST 본문 기반의 NDJSON 스트리밍**을
사용합니다(요청 본문이 JSON이어야 하기 때문). 취소 동작은 양방향으로
연결되어 있습니다. 서버는 클라이언트 연결 상태를 폴링하다가 `threading.Event`
를 시그널해 워커 스레드에서 실행 중인 필터 루프를 중단시킵니다.

### 3.4 Pydantic 스키마 (`backend/app/api/schemas.py`)

필터 파라미터는 `filter_type` 기반의 **차별 유니온(discriminated union)** 으로
모델링되어, 단일 `ExperimentRequest`로 세 가지 변형을 모두 깔끔하게
받을 수 있습니다.

```python
FilterParams = Annotated[
    Union[BasicFilterParams, AdaptiveFilterParams, MultiModelFilterParams],
    Field(discriminator="filter_type"),
]
```

주요 응답 모델:

- `ExperimentResult` — 전체 결과 봉투(타임스탬프, 센서 시계열, 건강 지수,
  실제/예측 RUL, 불확실성, 메트릭, 필터 통계, 원본 설정)
- `ExperimentSummary` — `GET /api/experiments`에서 사용하는 경량 행
  (큰 JSON 컬럼은 로드하지 않음)
- `MetaResponse` — `GET /api/meta/filters`가 반환하는 필터 카탈로그

### 3.5 서비스 계층

- **`services/predictor_service.py`** — 동기 오케스트레이션.
  `run_experiment(req)`는 `RULPredictor`를 만들고, 데이터를 시뮬레이션하고,
  필터를 실행하고, 메트릭을 평가한 뒤 JSON 안전 `ExperimentResult`를
  조립합니다(NaN/Inf는 `core/json_utils.sanitize_json`으로 정제).

- **`services/stream_service.py`** — 비동기 스트리밍.
  `stream_experiment(req, cancel_event)`는 NDJSON 인코딩된 이벤트를
  yield하는 비동기 제너레이터입니다.

  ```
  {"type":"start", "total": N, "config": {...}}
  {"type":"step",  "step": i, "total": N, "rul": r, "std": s,
                   "ess": e, "resampled": bool, "health_index": h}
  {"type":"done",  "cancelled": bool, "result": ExperimentResult}
  {"type":"error", "message": "..."}
  ```

  필터를 워커 스레드에서 실행하고, 스텝별 `on_step` 콜백을
  `asyncio.Queue`로 브리지합니다. `multi_model`은 스텝별 훅을 노출하지 않기
  때문에 본 엔드포인트에서 의도적으로 지원하지 않습니다.

### 3.6 영속성 계층

- **`backend/app/db.py`** — 단일 테이블 SQLite 스키마(`experiments`),
  동시 읽기를 위해 **WAL** 모드로 오픈합니다. 연결은 `connection()`
  컨텍스트 매니저로 제공되며, 테스트에서는 `set_db_path()`로 별도의
  데이터베이스를 주입할 수 있습니다.

  스키마:

  ```sql
  CREATE TABLE experiments (
    id          TEXT PRIMARY KEY,   -- uuid hex
    created_at  TEXT NOT NULL,      -- ISO-8601
    filter_type TEXT NOT NULL,
    data_length INTEGER NOT NULL,
    seed        INTEGER,
    config      TEXT NOT NULL,      -- ExperimentRequest의 JSON 직렬화
    result      TEXT NOT NULL,      -- ExperimentResult의 JSON 직렬화
    metrics     TEXT NOT NULL       -- 빠른 목록 조회용 부분 메트릭
  );
  CREATE INDEX idx_experiments_created_at ON experiments(created_at DESC);
  ```

- **`backend/app/repositories/experiments.py`** — 리포지토리 래퍼:
  `save`, `list_summaries`, `get`, `delete`, `delete_all`. 직렬화는
  `orjson`을 사용하며, 빠른 목록 조회를 위해 `metrics` 컬럼에는 핵심
  메트릭(`mae`, `rmse`, `accuracy_25h`, `overall_score`)만 비정규화해서
  저장합니다.

### 3.7 도메인/연산 계층

- **`data_loader.WindTurbineDataLoader`** — 5개의 상관 센서 채널(온도,
  진동, 전류, 전압, 출력)을 구성 가능한 열화 프로파일과 함께
  시뮬레이션하고, `[0, 1]` 범위의 **가중 건강 지수**를 계산하며, 이상치/
  통계 헬퍼를 제공합니다.

- **`particle_filter.ParticleFilterRUL`** — 핵심 파티클 필터:
  `initialize_particles → predict → update → resample → estimate` 흐름,
  systematic / multinomial / stratified 리샘플링, 열화 모델
  (`linear` / `exponential` / `weibull`), 관측 모델
  (`linear` / `exponential`)을 지원합니다. 인터랙티브/스트리밍 사용을
  위해 `on_step` 콜백과 `cancel_event`를 받는 `run_filter(...)` 메서드를
  제공합니다.

- **`particle_filter.AdaptiveParticleFilter`** — 동일 API에 더해 ESS
  기반으로 파티클 수를 `min_particles..max_particles` 범위에서 적응적으로
  조정합니다.

- **`particle_filter.MultiModelParticleFilter`** — 열화 모델별로 하나의
  서브 필터를 병렬 실행한 뒤 적응적 가중치로 결합합니다.

- **`rul_predictor.RULPredictor`** — 고수준 오케스트레이터: 데이터 로딩
  (시뮬레이션 또는 CSV/Excel), 전처리(이상치 제거 + 스무딩), 예측,
  평가, 시각화, 모델 저장/로드, 보고서/내보내기 생성.

- **`evaluation.PerformanceEvaluator`** — 기본 메트릭(MAE, RMSE, MAPE,
  R², 상관계수), 정확도 임계값(5h/10h/25h/50h), 시간 메트릭(안정성, 추세
  상관, 임계 영역 MAE, 지연 효과). 0~100 점수의 종합 평가는
  `RULPredictor`에서 계산합니다.

### 3.8 설정 (`backend/config.py`)

평범한 파이썬 데이터클래스로 기본값을 중앙 집중화하여 CLI(`backend/main.py`)
와 서비스 계층 양쪽에서 재사용합니다.

`FilterConfig`, `AdaptiveFilterConfig(FilterConfig)`, `MultiModelConfig`,
`DegradationConfig`, `PreprocessConfig`, `DataConfig`, `RunConfig`.

---

## 4. 프론트엔드 아키텍처

```mermaid
flowchart TB
    subgraph Bootstrap["부트스트랩"]
        Main[main.ts]
        AppV[App.vue]
        Router[router/index.ts]
    end
    subgraph Views["뷰"]
        Runner[views/ExperimentRunner.vue]
        Compare[views/ComparisonView.vue]
    end
    subgraph Components["컴포넌트"]
        TopNav[layout/TopNav.vue]
        Form[forms/FilterConfigForm.vue]
        HIChart[charts/HealthIndexChart.vue]
        RulChart[charts/RulPredictionChart.vue]
        CmpChart[charts/ComparisonChart.vue]
        Table[MetricsComparisonTable.vue]
    end
    subgraph State["Pinia 스토어"]
        Catalog[useCatalogStore.ts]
        Experiment[useExperimentStore.ts]
    end
    subgraph ApiLayer["API 계층 (src/api/)"]
        Client[client.ts]
        Meta[meta.ts]
        Exp[experiments.ts]
        Stream[stream.ts]
        Types[types.ts]
    end

    Main --> AppV --> Router
    Router --> Runner
    Router --> Compare
    AppV --> TopNav
    Runner --> Form
    Runner --> HIChart
    Runner --> RulChart
    Compare --> Table
    Compare --> CmpChart
    Compare --> HIChart
    Compare --> RulChart

    Runner --> Experiment
    Compare --> Experiment
    Form --> Catalog

    Experiment --> Exp
    Experiment --> Stream
    Catalog --> Meta
    Exp --> Client
    Meta --> Client
```

### 4.1 부트스트랩

- `main.ts`는 Pinia, 라우터, Tailwind, ECharts 설정을 설치한 뒤 `#app`에
  앱을 마운트합니다.
- `App.vue`는 `<TopNav>` + `<RouterView>`를 렌더링하고, 마운트 시점에
  `useExperimentStore.loadHistory()`를 호출합니다.
- `router/index.ts`는 두 개의 라우트를 정의합니다.
  - `/` → `ExperimentRunner.vue` (실행 + 시각화)
  - `/compare` → `ComparisonView.vue` (선택한 과거 실행 비교)

### 4.2 API 클라이언트 (`frontend/src/api/`)

| 파일 | 책임 |
|------|------|
| `client.ts`     | 공유 axios 인스턴스 (baseURL `/`, 타임아웃 120초) |
| `types.ts`      | 백엔드 Pydantic 모델을 미러링한 TS 인터페이스 |
| `meta.ts`       | `fetchMeta()` |
| `experiments.ts`| `runExperiment`, `listExperiments`, `getExperiment`, `deleteExperiment`, `deleteAllExperiments` |
| `stream.ts`     | `streamExperiment(req, onEvent)` — Fetch + ReadableStream 기반 NDJSON 파서, `{ cancel, done }` 반환. 클라이언트 측 취소를 위해 `AbortController` 사용 |

### 4.3 상태 관리 (`frontend/src/stores/`)

- **`useCatalogStore`** — 필터 카탈로그(`MetaResponse`)를 캐시.
- **`useExperimentStore`** — 메인 앱 상태:
  - `result`, `running`, `streaming`, `error`
  - `progress` — 라이브 스트림 누적 버퍼(`rul[]`, `std[]`, `ess[]`,
    `health_index[]`)
  - `summaries` — 서버에서 받은 `ExperimentSummary` 목록
  - `cache: Map<id, ExperimentResult>` — 지연 로드된 전체 결과
  - `selectedIds: Set<id>` — 비교 뷰에서 사용하는 선택 항목
  - 액션: `loadHistory`, `ensureLoaded`, `toggleSelected`,
    `registerResult`, `run`, `runStream`, `cancel`, `delete`,
    `deleteAll`. 헬퍼 `colorFor(id)`와 `labelFor(summary)`는 차트/테이블에
    쓰이는 결정론적 색상과 사람이 읽기 좋은 레이블을 제공합니다.

### 4.4 뷰 & 컴포넌트

- `ExperimentRunner.vue` — 좌측 사이드바에 `FilterConfigForm`, 우측에
  라이브/결과 차트와 히스토리 목록. 차트 데이터 소스는 스트리밍 `progress`
  버퍼와 완료된 `result` 사이를 전환하는 computed입니다.
- `ComparisonView.vue` — 스토어에서 `selectedEntries`를 가져와
  `MetricsComparisonTable` + 오버레이 차트로 렌더링.
- `forms/FilterConfigForm.vue` — 선택된 `filter_type`에 따라 보이는 필드가
  달라지는 동적 폼. 기본값은 카탈로그 스토어에서 가져옵니다.
- `charts/*` — ECharts 래퍼(`HealthIndexChart`, 불확실성 밴드를 포함한
  `RulPredictionChart`, 오버레이용 `ComparisonChart`).

---

## 5. 횡단 흐름

### 5.1 동기 실험

```mermaid
sequenceDiagram
    autonumber
    participant U as 사용자
    participant V as ExperimentRunner.vue
    participant S as useExperimentStore
    participant API as POST /api/experiments
    participant PS as predictor_service
    participant RP as RULPredictor
    participant DL as WindTurbineDataLoader
    participant PF as ParticleFilter*
    participant EV as PerformanceEvaluator
    participant DB as SQLite

    U->>V: 설정 후 "Run" 클릭
    V->>S: run(req)
    S->>API: POST ExperimentRequest
    API->>PS: run_experiment(req)
    PS->>RP: new RULPredictor(...)
    RP->>DL: simulate_sensor_data(seed)
    DL-->>RP: 센서 DataFrame + 건강 지수
    RP->>PF: run_filter(health_indices, ...)
    PF-->>RP: rul_pred[], uncertainty[]
    RP->>EV: evaluate_performance()
    EV-->>RP: metrics
    PS-->>API: ExperimentResult (정제 완료)
    API->>DB: experiments.save(result)
    API-->>S: ExperimentResult
    S->>V: result 설정 → 차트 렌더링
```

### 5.2 스트리밍 실험 (NDJSON)

```mermaid
sequenceDiagram
    autonumber
    participant V as ExperimentRunner.vue
    participant S as useExperimentStore
    participant API as POST /api/experiments/stream
    participant SS as stream_service
    participant T as 워커 스레드
    participant RP as RULPredictor / PF
    participant DB as SQLite

    V->>S: runStream(req)
    S->>API: fetch + ReadableStream (AbortController)
    API->>SS: stream_experiment(req, cancel_event)
    SS-->>S: {"type":"start", total, config}
    SS->>T: run_filter(on_step=cb, cancel_event) 시작
    loop 스텝마다
        RP-->>T: on_step(step, rul, std, ess, ...)
        T-->>SS: "step" 이벤트 enqueue
        SS-->>S: NDJSON "step"
        S->>V: progress 버퍼 증가 → 라이브 차트 업데이트
    end
    Note over V,S: 사용자가 Cancel 클릭 → AbortController.abort()
    S-->>API: 연결 종료
    API->>SS: cancel_event.set()
    SS-->>S: {"type":"done", cancelled, result}
    API->>DB: experiments.save(result)
```

### 5.3 히스토리 / 비교

1. 부팅 시 `App.vue`가 `useExperimentStore.loadHistory()`를 호출 →
   `GET /api/experiments` (요약만).
2. 사용자가 `toggleSelected(id)`로 실험을 선택하면 `ensureLoaded(id)`가
   `GET /api/experiments/{id}`를 지연 호출하여 전체 결과를 캐시합니다.
3. `ComparisonView`가 `selectedEntries`를 읽어 `MetricsComparisonTable` +
   `ComparisonChart`에 전달합니다.

---

## 6. 영속성 모델

- 단일 테이블 SQLite 데이터베이스(`backend/data/experiments.db`, WAL 모드).
- 스키마 유연성을 위해 전체 요청과 결과를 JSON 컬럼으로 저장합니다.
  빠른 목록 조회를 위해 핵심 메트릭(`mae`, `rmse`, `accuracy_25h`,
  `overall_score`)만 `metrics` 컬럼에 비정규화합니다.
- 목록 엔드포인트는 의도적으로 경량 `ExperimentSummary` 행만 반환하고,
  전체 결과는 필요 시 지연 로드합니다.
- 테스트에서는 `db.set_db_path(...)`(`backend/tests/conftest.py` 참고)로
  임시 데이터베이스 경로를 주입합니다.

---

## 7. 품질 / 도구

- **테스트** (`backend/tests/`):
  - `test_api.py` — FastAPI 엔드포인트(health, meta, CRUD, 스트리밍)
  - `test_particle_filter.py` — 파티클 필터 단위 테스트
  - `test_evaluation.py` — 메트릭 계산
  - `test_persistence.py` — SQLite 리포지토리
  - `test_utils.py` — 시드 / 재현성
  - `conftest.py` — 픽스처(DB 경로 주입, `app` 픽스처)
- **정적 안전성**: Pydantic v2 차별 유니온이 선택된 `filter_type`에 맞는
  파라미터 페이로드를 보장합니다.
- **JSON 안전성**: `core/json_utils.sanitize_json`이 응답 직전 NaN/±Inf를
  제거합니다.
- **헤드리스 플로팅**: `app/main.py`에서 `matplotlib.use("Agg")`를 강제하여
  동일 도메인 코드가 디스플레이 없이 API 프로세스 내부에서도 그림을
  렌더링할 수 있게 합니다.

---

## 8. 단독 CLI

`backend/main.py`는 FastAPI를 거치지 않고 동일한 도메인 계층을 사용하는
자체 CLI입니다. 단일 예측 실행, 필터 비교, 파라미터 스윕(파티클 수 ×
공정 노이즈), 데모 모드를 지원합니다. 출력물은 `backend/results/`,
`backend/models/`, `backend/reports/`, `backend/figures/`에 저장됩니다.

---

## 9. 확장 포인트

- **새 필터 변형** — `backend/particle_filter.py`에 클래스를 추가하고,
  `RULPredictor._initialize_filter`에 분기를 등록한 뒤,
  `app/api/schemas.py`의 차별 유니온에 Pydantic 파라미터 모델을 추가합니다.
  필요하면 스트리밍을 위해 `on_step`을 연결합니다.
- **새 열화/관측 모델** — `ParticleFilterRUL`의 `predict` / `update`
  분기를 확장하고, `MetaResponse.degradation_models` /
  `observation_models`로 모델 이름을 노출합니다.
- **새 메트릭** — `evaluation.PerformanceEvaluator`에 추가한 뒤, 요약
  목록에 노출하려면 `FilterStats` / `_pick_metrics`에 함께 반영합니다.
- **새 영속성 백엔드** — 함수 시그니처를 유지한 채
  `repositories/experiments.py`를 교체합니다(나머지 앱은 전송 방식이
  아닌 호출 시그니처에만 의존).
