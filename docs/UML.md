# UML 다이어그램 — 풍력터빈 RUL 예측 (파티클 필터)

이 문서는 본 프로젝트의 UML 뷰를 제공합니다. 백엔드 도메인 및 서비스 계층의
클래스 다이어그램, 프론트엔드 상태/API 계층의 클래스 다이어그램, 시스템
컴포넌트 다이어그램, 그리고 주요 런타임 흐름(동기 실행, 스트리밍 실행,
히스토리/비교)에 대한 시퀀스 다이어그램을 담고 있습니다.

모든 다이어그램은 [Mermaid](https://mermaid.js.org/)를 사용하며, GitHub,
VS Code, JetBrains IDE(Mermaid 플러그인 필요), 그리고 대부분의 최신 마크다운
뷰어에서 그대로 렌더링됩니다.

---

## 1. 백엔드 — 도메인 클래스 다이어그램

핵심 연산 계층은 파티클 필터 패밀리와 고수준 RUL 오케스트레이터를
구현합니다.

```mermaid
classDiagram
    direction LR

    class ParticleFilterRUL {
      +int n_particles
      +float process_noise
      +float measurement_noise
      +float resample_threshold
      +ndarray particles
      +ndarray weights
      +list rul_estimates
      +list uncertainties
      +list effective_sample_sizes
      +list resampling_history
      +initialize_particles(initial_rul_range, distribution) None
      +predict(dt, degradation_model) None
      +update(health_index, observation_model) None
      +resample(method) bool
      +estimate() tuple~float,float~
      +get_confidence_interval(confidence) tuple~float,float~
      +calculate_ess() float
      +run_filter(health_indices, dt, degradation_model, observation_model, on_step, cancel_event) tuple
      +get_filter_statistics() dict
      +reset() None
    }

    class AdaptiveParticleFilter {
      +int min_particles
      +int max_particles
      +list adaptation_history
      +adapt_particle_number() None
      -_resize_particles(new_n) None
    }

    class MultiModelParticleFilter {
      +list~str~ models
      +dict~str, ParticleFilterRUL~ filters
      +ndarray model_weights
      +list model_weight_history
      +list combined_estimates
      +initialize_all_filters(**kwargs) None
      +run_combined_filter(health_indices, **kwargs) tuple
      -_update_model_weights(model_results, current_step) None
    }

    class WindTurbineDataLoader {
      +int turbine_id
      +int data_length
      +DataFrame data
      +simulate_sensor_data(seed) DataFrame
      +get_health_index(data) ndarray
      +get_sensor_statistics(data) dict
      +detect_anomalies(data, threshold) dict
      -_apply_temperature_degradation() None
      -_apply_vibration_degradation() None
      -_normalize_sensor(values) ndarray
    }

    class RULPredictor {
      +int turbine_id
      +str filter_type
      +dict filter_params
      +WindTurbineDataLoader data_loader
      +ParticleFilterRUL filter
      +DataFrame sensor_data
      +ndarray health_indices
      +ndarray true_rul
      +ndarray rul_predictions
      +ndarray uncertainties
      +dict performance_metrics
      +load_data(data_source, file_path, data_length) DataFrame
      +preprocess_data(smoothing_window, outlier_threshold) None
      +predict_rul(initial_rul_range, **kwargs) tuple
      +evaluate_performance() dict
      +visualize_results(save_path, show_confidence, show_components) None
      +save_model(file_path) None
      +load_model(file_path) None
      +export_results(file_path, format) None
      +generate_report() str
      +real_time_prediction(new_sensor_data, update_filter) tuple
      -_initialize_filter() None
      -_calculate_simple_overall_score() float
    }

    class PerformanceEvaluator {
      +calculate_basic_metrics(true_values, predicted_values) dict
      +calculate_accuracy_metrics(true_values, predicted_values, thresholds) dict
      +calculate_temporal_metrics(true_values, predicted_values) dict
    }

    class ComparativeAnalyzer {
      +run_comparative_study(...) dict
    }

    ParticleFilterRUL <|-- AdaptiveParticleFilter : 상속
    MultiModelParticleFilter "1" o-- "many" ParticleFilterRUL : 집합
    RULPredictor "1" --> "1" WindTurbineDataLoader : 소유
    RULPredictor "1" --> "1" ParticleFilterRUL : 소유 (또는 하위 클래스)
    RULPredictor ..> PerformanceEvaluator : 사용
    ComparativeAnalyzer ..> RULPredictor : 사용
```

> `RULPredictor.filter`는 들어오는 `filter_type`에 따라 `ParticleFilterRUL`,
> `AdaptiveParticleFilter`, `MultiModelParticleFilter` 중 하나입니다.

---

## 2. 백엔드 — 설정 클래스 다이어그램

`backend/config.py`의 데이터클래스는 단순한 값 객체입니다.

```mermaid
classDiagram
    direction LR

    class FilterConfig {
      +int n_particles
      +float process_noise
      +float measurement_noise
      +float resample_threshold
      +tuple initial_rul_range
      +to_dict() dict
    }
    class AdaptiveFilterConfig {
      +int min_particles
      +int max_particles
      +float ess_low_threshold
      +float ess_high_threshold
    }
    class MultiModelConfig {
      +list~str~ models
      +int n_particles_per_model
    }
    class DegradationConfig {
      +float max_rul
      +float linear_rate
      +float exponential_alpha
      +float weibull_shape
      +float weibull_scale
      +float observation_decay
    }
    class PreprocessConfig {
      +int smoothing_window
      +float outlier_threshold
    }
    class DataConfig {
      +int data_length
      +int seed
    }
    class RunConfig {
      +FilterConfig filter
      +DegradationConfig degradation
      +PreprocessConfig preprocess
      +DataConfig data
    }

    FilterConfig <|-- AdaptiveFilterConfig
    RunConfig o-- FilterConfig
    RunConfig o-- DegradationConfig
    RunConfig o-- PreprocessConfig
    RunConfig o-- DataConfig
```

---

## 3. 백엔드 — FastAPI / 서비스 / 리포지토리 클래스 다이어그램

```mermaid
classDiagram
    direction TB

    class FastAPI {
      <<framework>>
    }
    class APIRouter {
      <<fastapi>>
      +get_meta() MetaResponse
      +create_experiment(req) ExperimentResult
      +create_experiment_stream(req, request) StreamingResponse
      +list_experiments(limit) List~ExperimentSummary~
      +get_experiment(experiment_id) ExperimentResult
      +delete_experiment(experiment_id) None
      +delete_all_experiments() None
    }

    class ExperimentRequest {
      <<pydantic>>
      +int turbine_id
      +int data_length
      +Optional~int~ seed
      +FilterParams filter_params
      +str degradation_model
      +str observation_model
      +tuple initial_rul_range
      +PreprocessOptions preprocess
    }
    class BasicFilterParams {
      <<pydantic>>
      +Literal filter_type = "basic"
      +int n_particles
      +float process_noise
      +float measurement_noise
      +float resample_threshold
    }
    class AdaptiveFilterParams {
      <<pydantic>>
      +Literal filter_type = "adaptive"
      +int initial_particles
      +int min_particles
      +int max_particles
      +float process_noise
      +float measurement_noise
      +float resample_threshold
    }
    class MultiModelFilterParams {
      <<pydantic>>
      +Literal filter_type = "multi_model"
      +List~str~ models
      +int n_particles_per_model
      +float process_noise
      +float measurement_noise
      +float resample_threshold
    }
    class PreprocessOptions {
      <<pydantic>>
      +bool enabled
      +int smoothing_window
      +float outlier_threshold
    }

    class ExperimentResult {
      <<pydantic>>
      +str experiment_id
      +str created_at
      +ExperimentRequest config
      +List~float~ timestamps
      +SensorSeries sensor
      +List~float~ health_index
      +Optional~List~float~~ rul_true
      +List~float~ rul_pred
      +List~float~ uncertainty
      +dict metrics
      +FilterStats filter_stats
    }
    class ExperimentSummary {
      <<pydantic>>
      +str experiment_id
      +str created_at
      +str filter_type
      +int data_length
      +Optional~int~ seed
      +dict metrics
    }
    class FilterStats {
      <<pydantic>>
      +Optional~int~ total_steps
      +Optional~float~ resampling_rate
      +Optional~float~ average_ess
      +Optional~float~ final_rul_estimate
    }
    class MetaResponse {
      <<pydantic>>
      +List~FilterCatalogEntry~ filters
      +List~str~ degradation_models
      +List~str~ observation_models
    }
    class FilterCatalogEntry {
      <<pydantic>>
      +str filter_type
      +str display_name
      +dict defaults
    }

    class PredictorService {
      <<module>>
      +run_experiment(req) ExperimentResult
      -_extract_filter_stats(predictor) FilterStats
      -_to_list(arr) list
    }
    class StreamService {
      <<module>>
      +stream_experiment(req, cancel_event) AsyncIterator~bytes~
      -_encode(event) bytes
    }
    class ExperimentsRepository {
      <<module>>
      +save(result) None
      +list_summaries(limit) List~ExperimentSummary~
      +get(experiment_id) Optional~ExperimentResult~
      +delete(experiment_id) bool
      +delete_all() int
      -_dumps(obj) str
      -_pick_metrics(metrics) dict
    }
    class DB {
      <<module>>
      +connection() ContextManager
      +init_db() None
      +reset_db() None
      +get_db_path() Path
      +set_db_path(path) None
    }
    class Paths {
      <<module>>
      +ensure_output_dirs() None
    }
    class JsonUtils {
      <<module>>
      +sanitize_json(value) Any
    }

    FastAPI o-- APIRouter
    APIRouter ..> ExperimentRequest : 검증
    APIRouter ..> ExperimentResult : 반환
    APIRouter ..> PredictorService : 호출
    APIRouter ..> StreamService : 호출
    APIRouter ..> ExperimentsRepository : 호출
    ExperimentRequest o-- PreprocessOptions
    ExperimentRequest o-- BasicFilterParams
    ExperimentRequest o-- AdaptiveFilterParams
    ExperimentRequest o-- MultiModelFilterParams
    ExperimentResult o-- FilterStats
    MetaResponse o-- FilterCatalogEntry
    PredictorService ..> RULPredictor : 생성
    StreamService ..> RULPredictor : 생성
    ExperimentsRepository ..> DB : 사용
    PredictorService ..> JsonUtils : 사용
    APIRouter ..> Paths : 사용
```

> `FilterParams`는 `filter_type` 기반 Pydantic v2 차별 유니온이며,
> `BasicFilterParams | AdaptiveFilterParams | MultiModelFilterParams`를
> 대상으로 합니다.

---

## 4. 프론트엔드 — 스토어 / API 클래스 다이어그램

```mermaid
classDiagram
    direction TB

    class useExperimentStore {
      <<pinia store>>
      +ExperimentResult|null result
      +boolean running
      +boolean streaming
      +string|null error
      +LiveProgress progress
      +ExperimentSummary[] summaries
      +Map~string,ExperimentResult~ cache
      +Set~string~ selectedIds
      +boolean historyLoading
      +selectedEntries : HistoryEntry[]  // computed
      +loadHistory() Promise~void~
      +ensureLoaded(id) Promise~void~
      +toggleSelected(id) void
      +registerResult(res) void
      +run(req) Promise~ExperimentResult~
      +runStream(req) Promise~void~
      +cancel() void
      +delete(id) Promise~void~
      +deleteAll() Promise~void~
      +colorFor(id) string
      +labelFor(summary) string
    }

    class useCatalogStore {
      <<pinia store>>
      +MetaResponse|null meta
      +boolean loading
      +string|null error
      +load(force?) Promise~void~
    }

    class ExperimentsApi {
      <<module>>
      +runExperiment(req) Promise~ExperimentResult~
      +listExperiments() Promise~ExperimentSummary[]~
      +getExperiment(id) Promise~ExperimentResult~
      +deleteExperiment(id) Promise~void~
      +deleteAllExperiments() Promise~void~
    }

    class MetaApi {
      <<module>>
      +fetchMeta() Promise~MetaResponse~
    }

    class StreamApi {
      <<module>>
      +streamExperiment(req, onEvent) StreamHandle
    }

    class HttpClient {
      <<axios>>
      +AxiosInstance http
    }

    class LiveProgress {
      <<interface>>
      +number[] rul
      +number[] std
      +number[] ess
      +number[] health_index
      +number step
      +number total
    }

    class StreamHandle {
      <<interface>>
      +cancel() void
      +Promise~void~ done
    }

    class StreamEvent {
      <<type union>>
      +"start"|"step"|"done"|"error" type
    }

    useExperimentStore --> ExperimentsApi : 사용
    useExperimentStore --> StreamApi : 사용
    useCatalogStore --> MetaApi : 사용
    ExperimentsApi --> HttpClient : 사용
    MetaApi --> HttpClient : 사용
    StreamApi ..> StreamEvent : 발행
    StreamApi ..> StreamHandle : 반환
    useExperimentStore o-- LiveProgress
```

---

## 5. 프론트엔드 — 컴포넌트 계층

```mermaid
classDiagram
    direction TB

    class App {
      <<vue>>
      +onMounted() void
    }
    class TopNav {
      <<vue>>
    }
    class ExperimentRunner {
      <<vue>>
      +chartSource : computed
      +progressPct : computed
      +isMultiModel : computed
      +onRun() void
      +onStream() void
      +onCancel() void
    }
    class ComparisonView {
      <<vue>>
    }
    class FilterConfigForm {
      <<vue>>
      +modelValue : ExperimentRequest
      +emit("update:modelValue")
    }
    class HealthIndexChart {
      <<vue>>
    }
    class RulPredictionChart {
      <<vue>>
    }
    class ComparisonChart {
      <<vue>>
    }
    class MetricsComparisonTable {
      <<vue>>
    }

    App o-- TopNav
    App o-- ExperimentRunner : 라우트 "/"
    App o-- ComparisonView : 라우트 "/compare"
    ExperimentRunner o-- FilterConfigForm
    ExperimentRunner o-- HealthIndexChart
    ExperimentRunner o-- RulPredictionChart
    ComparisonView o-- MetricsComparisonTable
    ComparisonView o-- ComparisonChart
    ComparisonView o-- HealthIndexChart
    ComparisonView o-- RulPredictionChart
```

---

## 6. 시스템 — 컴포넌트 다이어그램

```mermaid
flowchart TB
    subgraph Client["클라이언트 (브라우저)"]
        direction TB
        Views["Vue 뷰\n(ExperimentRunner, ComparisonView)"]
        Comps["컴포넌트\n(폼, 차트, 테이블)"]
        Stores["Pinia 스토어\n(useExperimentStore, useCatalogStore)"]
        ApiFE["API 클라이언트\n(experiments.ts, meta.ts, stream.ts)"]
    end

    subgraph Server["서버 (FastAPI)"]
        direction TB
        Middlewares["CORS + GZip + ORJSON"]
        Router["api/routes.py"]
        Schemas["Pydantic v2 스키마"]
        Pred["services/predictor_service.py"]
        Stream["services/stream_service.py"]
        Repo["repositories/experiments.py"]
        Core["core/ (paths, json_utils)"]
    end

    subgraph Compute["연산 계층"]
        direction TB
        RP["RULPredictor"]
        PF["파티클 필터 패밀리\n(Basic / Adaptive / MultiModel)"]
        DL["WindTurbineDataLoader"]
        EV["PerformanceEvaluator"]
    end

    subgraph Storage["저장소"]
        DB[("SQLite\nbackend/data/experiments.db")]
        FS[("파일 시스템\nmodels/ reports/ results/ figures/")]
    end

    Views --> Comps
    Views --> Stores
    Stores --> ApiFE
    ApiFE -->|HTTP JSON / NDJSON| Middlewares
    Middlewares --> Router
    Router --> Schemas
    Router --> Pred
    Router --> Stream
    Router --> Repo
    Router --> Core
    Pred --> RP
    Stream --> RP
    RP --> DL
    RP --> PF
    RP --> EV
    Repo --> DB
    RP --> FS
```

---

## 7. 시퀀스 — 동기 실험

```mermaid
sequenceDiagram
    autonumber
    participant U as 사용자
    participant V as ExperimentRunner.vue
    participant ST as useExperimentStore
    participant HC as axios http
    participant API as FastAPI /api/experiments
    participant PS as predictor_service
    participant RP as RULPredictor
    participant DL as WindTurbineDataLoader
    participant PF as ParticleFilter*
    participant EV as PerformanceEvaluator
    participant REP as experiments repository
    participant DB as SQLite

    U->>V: 설정 후 Run 클릭
    V->>ST: run(req)
    ST->>HC: POST /api/experiments (ExperimentRequest)
    HC->>API: HTTP POST
    API->>PS: run_experiment(req)
    PS->>RP: new RULPredictor(turbine_id, filter_type, params)
    RP->>DL: simulate_sensor_data(seed)
    DL-->>RP: DataFrame, health_index, true_rul
    RP->>PF: run_filter(health_index, ...)
    PF-->>RP: (rul_pred, uncertainty)
    RP->>EV: evaluate_performance()
    EV-->>RP: metrics
    PS-->>API: ExperimentResult (정제 완료)
    API->>REP: save(result)
    REP->>DB: INSERT OR REPLACE
    API-->>HC: 200 ExperimentResult
    HC-->>ST: result
    ST->>V: result 설정 (차트 렌더링)
```

---

## 8. 시퀀스 — 스트리밍 실험 (NDJSON)

```mermaid
sequenceDiagram
    autonumber
    participant V as ExperimentRunner.vue
    participant ST as useExperimentStore
    participant FE as stream.ts (fetch+ReadableStream)
    participant API as FastAPI /api/experiments/stream
    participant SS as stream_service
    participant Q as asyncio.Queue
    participant W as 워커 스레드
    participant RP as RULPredictor / PF
    participant REP as experiments repository

    V->>ST: runStream(req)
    ST->>FE: streamExperiment(req, onEvent)
    FE->>API: POST (AbortController 부착)
    API->>SS: stream_experiment(req, cancel_event)
    SS-->>FE: NDJSON {"type":"start", total, config}
    SS->>W: run_filter(on_step=cb, cancel_event) 시작
    loop 스텝마다
        RP->>W: on_step(step, rul, std, ess, health_index, resampled)
        W->>Q: put("step", ...)
        SS->>Q: get()
        SS-->>FE: NDJSON {"type":"step", ...}
        FE->>ST: onEvent("step", ...) → progress 버퍼 증가
        ST->>V: 차트 업데이트
    end
    alt 사용자 취소
        V->>ST: cancel()
        ST->>FE: handle.cancel()
        FE->>API: AbortController.abort()
        API->>SS: cancel_event.set()
        RP-->>W: 루프 중단
    end
    SS-->>FE: NDJSON {"type":"done", cancelled, result}
    FE->>ST: onEvent("done", result)
    API->>REP: save(result)
    ST->>V: 최종 결과 (차트 마무리)
```

---

## 9. 시퀀스 — 히스토리 & 비교

```mermaid
sequenceDiagram
    autonumber
    participant A as App.vue
    participant ST as useExperimentStore
    participant API as FastAPI
    participant REP as experiments repository
    participant DB as SQLite
    participant CV as ComparisonView.vue

    A->>ST: loadHistory()
    ST->>API: GET /api/experiments
    API->>REP: list_summaries(limit=200)
    REP->>DB: SELECT (요약 컬럼)
    DB-->>REP: rows
    REP-->>API: List~ExperimentSummary~
    API-->>ST: summaries

    Note over CV,ST: 사용자가 /compare에서 실험 토글
    CV->>ST: toggleSelected(id)
    ST->>ST: ensureLoaded(id) — 캐시 미스?
    alt 캐시되지 않음
        ST->>API: GET /api/experiments/{id}
        API->>REP: get(id)
        REP->>DB: SELECT 전체 행
        DB-->>REP: row
        REP-->>API: ExperimentResult
        API-->>ST: ExperimentResult (캐시됨)
    end
    ST->>CV: selectedEntries (computed)
    CV->>CV: MetricsComparisonTable + ComparisonChart 렌더링
```

---

## 10. 상태 — 라이브 스트리밍 진행

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Running: run(req) — 동기
    Idle --> Streaming: runStream(req)

    Running --> Idle: 결과 수신
    Running --> Error: HTTP 오류

    Streaming --> Streaming: "step" 이벤트 → 버퍼 증가
    Streaming --> Idle: "done" (취소 아님)
    Streaming --> Cancelled: cancel() — AbortController.abort()
    Streaming --> Error: "error" 이벤트 / 네트워크 오류
    Cancelled --> Idle: 정리

    Error --> Idle: 오류 해제
```

---

## 11. 표기 규약 메모

- `<<pydantic>>`, `<<pinia store>>`, `<<vue>>`, `<<module>>`, `<<fastapi>>`
  스테레오타입은 단순 클래스로 매핑되지 않는 요소 종류를 구분하기 위해
  사용됩니다.
- `o--`는 집합(공유 보유), `*--`는 합성(전용 보유), `..>`는 사용/의존,
  `<|--`는 상속 관계입니다.
- 인터페이스 전용 항목(TypeScript 인터페이스, 유니온 타입)은 `<<interface>>`
  또는 `<<type union>>`으로 렌더링됩니다.
- 본 문서에 나열된 메서드와 필드는 작성 시점의 코드를 반영합니다. 도메인 /
  스키마가 변경되면 함께 갱신해 주세요.
