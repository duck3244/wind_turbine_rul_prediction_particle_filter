# Wind Turbine RUL Prediction with Particle Filter

풍력 터빈의 **잔여 수명(Remaining Useful Life, RUL)** 을 파티클 필터로
추정하는 풀스택 프로젝트입니다. 시뮬레이션된 센서 시계열로부터 건강 지수를
산출하고, 기본 / 적응형 / 다중 모델 파티클 필터로 RUL과 불확실성을 예측합니다.

- **백엔드**: FastAPI (REST + NDJSON 스트리밍) + 도메인 코어 (NumPy / pandas /
  scikit-learn / matplotlib) + SQLite 영속화
- **프론트엔드**: Vue 3 + TypeScript + Pinia + Vue Router + ECharts + Tailwind
- **단독 CLI**: `backend/main.py` 로 실험·비교·파라미터 스윕·데모 실행

> 자세한 아키텍처와 다이어그램은 [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md)
> 와 [`docs/UML.md`](docs/UML.md) 를 참고하세요.

![Wind Turbine RUL 대시보드 데모](demo.png)

---

## 주요 기능

- **센서 시뮬레이션 & 건강 지수**: 5개 채널(온도·진동·전류·전압·출력)의
  열화 패턴을 합성하고 가중 건강 지수(0~1)를 계산
- **파티클 필터 3종**: 기본 SIR, ESS 기반 적응형, 다중 열화 모델 결합
- **열화/관측 모델 선택**: 열화는 `linear / exponential / weibull`, 관측은
  `linear / exponential`
- **REST API & 실시간 스트리밍**: 한 번에 결과 반환(POST), 또는 스텝별
  NDJSON 스트리밍(POST) — 클라이언트 취소 지원
- **실험 영속화**: SQLite에 설정/결과/요약 메트릭 저장, 목록·상세·삭제
  엔드포인트
- **Vue 대시보드**: 실험 설정 폼, 라이브 차트, 히스토리, 다중 실험 비교
- **단독 CLI**: 단일 예측, 필터 비교, 파라미터 스윕(파티클 수 × 공정 노이즈),
  데모

---

## 프로젝트 구조

```
wind_turbine_rul_prediction_particle_filter/
├── backend/
│   ├── app/                       # FastAPI 애플리케이션
│   │   ├── main.py                # create_app() — 미들웨어, 라우터, /health
│   │   ├── db.py                  # SQLite 연결 + 스키마
│   │   ├── api/                   # routes.py, schemas.py
│   │   ├── services/              # predictor_service.py, stream_service.py
│   │   ├── repositories/          # experiments.py
│   │   └── core/                  # paths.py, json_utils.py
│   ├── particle_filter.py         # ParticleFilterRUL / Adaptive / MultiModel
│   ├── rul_predictor.py           # RULPredictor (오케스트레이터)
│   ├── data_loader.py             # WindTurbineDataLoader
│   ├── evaluation.py              # PerformanceEvaluator
│   ├── config.py                  # 데이터클래스 설정
│   ├── utils.py                   # set_global_seed
│   ├── main.py                    # 단독 CLI 엔트리 포인트
│   ├── tests/                     # Pytest 스위트
│   ├── data/                      # SQLite db (experiments.db)
│   ├── models/  reports/  results/  figures/  logs/
│   ├── requirements.txt           # 도메인/연산용 의존성
│   └── requirements-api.txt       # FastAPI 스택
├── frontend/
│   ├── src/
│   │   ├── api/                   # client, experiments, meta, stream, types
│   │   ├── stores/                # useCatalogStore, useExperimentStore
│   │   ├── views/                 # ExperimentRunner, ComparisonView
│   │   ├── components/            # forms, charts, layout, MetricsComparisonTable
│   │   └── router/  main.ts  App.vue
│   ├── vite.config.ts             # /api → http://127.0.0.1:8000 프록시
│   ├── tailwind.config.js  tsconfig.json  package.json
└── docs/
    ├── ARCHITECTURE.md            # 시스템 아키텍처 (Mermaid 다이어그램 포함)
    └── UML.md                     # UML 다이어그램 모음
```

---

## 설치

### 사전 요구

- Python 3.10+ (권장)
- Node.js 18.18 이상 21 미만 (`frontend/package.json` `engines` 필드 기준)
- pip / npm

### 백엔드 설치

```bash
cd backend
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-api.txt
```

`requirements.txt` 는 도메인/연산 패키지(numpy, pandas, scipy,
scikit-learn, matplotlib 등), `requirements-api.txt` 는 FastAPI 스택(fastapi,
uvicorn, pydantic v2, orjson, httpx 테스트용)입니다.

### 프론트엔드 설치

```bash
cd frontend
npm install
```

---

## 실행

### 1) 백엔드 API 서버

저장소 루트에서:

```bash
uvicorn backend.app.main:app --reload --port 8000
```

또는 `backend/` 폴더 안에서:

```bash
cd backend
uvicorn app.main:app --reload --port 8000
```

기본 엔드포인트:

- 헬스체크: `GET http://127.0.0.1:8000/health`
- 인터랙티브 문서(OpenAPI): `http://127.0.0.1:8000/docs`

### 2) 프론트엔드 개발 서버

```bash
cd frontend
npm run dev
```

기본 주소는 `http://localhost:5173` 이며, `vite.config.ts` 의 프록시 설정으로
`/api` 요청이 `http://127.0.0.1:8000` 으로 전달됩니다. 따라서 백엔드 서버가
함께 떠 있어야 합니다.

빌드 & 미리보기:

```bash
npm run build      # vue-tsc + vite build
npm run preview
npm run typecheck
```

### 3) 단독 CLI

FastAPI 없이 도메인 계층만으로 실험을 돌리려면 `backend/main.py` 를 사용합니다.

```bash
cd backend
python main.py --mode demo                                 # 데모
python main.py --mode single --turbine-id 1 \
  --filter-type basic --n-particles 1000                   # 단일 예측
python main.py --mode comparison --data-length 200         # 필터 비교
python main.py --mode analysis --turbine-id 1              # 파라미터 스윕
python main.py --mode single \
  --data-source file --data-file your_data.csv             # CSV 입력
```

산출물은 `backend/results/`, `backend/models/`, `backend/reports/`,
`backend/figures/` 에 저장됩니다.

---

## API 엔드포인트

| 메서드 | 경로 | 설명 |
|--------|------|------|
| GET    | `/health`                   | 라이브니스 프로브 |
| GET    | `/api/meta/filters`         | 필터 카탈로그 + 지원 열화/관측 모델 |
| POST   | `/api/experiments`          | 실험 동기 실행 → `ExperimentResult` 반환 + 저장 |
| POST   | `/api/experiments/stream`   | NDJSON 스트리밍 실행 (basic/adaptive 전용) |
| GET    | `/api/experiments`          | `ExperimentSummary` 목록 (최신순, 기본 200건) |
| GET    | `/api/experiments/{id}`     | 단일 실험 전체 결과 조회 |
| DELETE | `/api/experiments/{id}`     | 실험 1건 삭제 |
| DELETE | `/api/experiments`          | 전체 삭제 |

### 동기 실험 호출 예

```bash
curl -X POST http://127.0.0.1:8000/api/experiments \
  -H 'Content-Type: application/json' \
  -d '{
    "turbine_id": 1,
    "data_length": 200,
    "seed": 42,
    "filter_params": {
      "filter_type": "basic",
      "n_particles": 1000,
      "process_noise": 5.0,
      "measurement_noise": 0.1,
      "resample_threshold": 0.5
    },
    "degradation_model": "linear",
    "observation_model": "linear",
    "initial_rul_range": [400, 500],
    "preprocess": {"enabled": true, "smoothing_window": 5, "outlier_threshold": 3.0}
  }'
```

### 스트리밍 NDJSON 이벤트 형식

```
{"type":"start", "total": N, "config": {...}}
{"type":"step",  "step": i, "total": N, "rul": r, "std": s,
                 "ess": e, "resampled": bool, "health_index": h}
{"type":"done",  "cancelled": bool, "result": ExperimentResult}
{"type":"error", "message": "..."}
```

프론트엔드는 Fetch + ReadableStream 으로 라인 단위 파싱하며, 사용자가
취소하면 `AbortController.abort()` → 서버 측 `cancel_event` 가 트리거되어
필터 루프가 안전하게 멈춥니다.

---

## 알고리즘 요약

### Sequential Importance Resampling (SIR)

1. **Predict** — 열화 모델(`linear / exponential / weibull`)에 따라 파티클의
   RUL을 감소시키고 공정 노이즈를 더함
2. **Update** — 관측 모델(`linear / exponential`)로 건강 지수에 대한
   가능도(likelihood)를 계산하여 가중치 갱신
3. **Resample** — 효과적 샘플 크기(ESS)가 임계값 이하일 때
   systematic / multinomial / stratified 방식으로 재샘플링
4. **Estimate** — 가중 평균 RUL과 표준편차, 분위수 기반 신뢰구간 산출

### 필터 변형

| 클래스 | 특징 |
|--------|------|
| `ParticleFilterRUL`         | 표준 SIR, 고정 파티클 수 |
| `AdaptiveParticleFilter`    | ESS 기반 파티클 수 동적 조정 (`min_particles..max_particles`) |
| `MultiModelParticleFilter`  | 열화 모델별 서브 필터를 병렬 실행 후 적응적 가중치로 결합 |

---

## 평가 지표

`evaluation.PerformanceEvaluator` 는 다음 지표를 산출합니다.

- **기본**: MAE, MSE, RMSE, MAPE, MDAPE, SMAPE, R², 상관계수
- **정확도**: 5h / 10h / 25h / 50h 임계값 기준 정확도, 임계 영역 MAE
- **시간**: 예측 안정성, 추세 상관, 지연 효과
- **종합 점수**: `RULPredictor._calculate_simple_overall_score()` 로 0~100 산출

---

## 영속성

- SQLite 단일 테이블 `experiments` (`backend/data/experiments.db`, WAL 모드)
- 설정/결과 전체는 JSON 컬럼으로 저장, 목록 조회용으로 핵심 메트릭(`mae`,
  `rmse`, `accuracy_25h`, `overall_score`)만 비정규화
- 목록 엔드포인트는 경량 `ExperimentSummary` 만 반환하고 전체는 지연 로드
- 테스트는 `backend/tests/conftest.py` 의 `db.set_db_path(...)` 로 임시 DB 주입

---

## 테스트

```bash
cd backend
pytest                       # 전체
pytest tests/test_api.py     # API 엔드포인트
pytest tests/test_particle_filter.py
```

| 파일 | 다루는 내용 |
|------|-------------|
| `test_api.py`             | FastAPI 엔드포인트 (health, meta, CRUD, 스트리밍) |
| `test_particle_filter.py` | 파티클 필터 단위 테스트 |
| `test_evaluation.py`      | 평가 메트릭 계산 |
| `test_persistence.py`     | SQLite 리포지토리 |
| `test_utils.py`           | 시드 / 재현성 |
| `conftest.py`             | 픽스처 (DB 경로 주입, `app` 픽스처) |

---

## 파이썬에서 직접 사용

```python
from rul_predictor import RULPredictor

predictor = RULPredictor(
    turbine_id=1,
    filter_type="basic",
    filter_params={"n_particles": 1000, "process_noise": 5.0},
)

predictor.load_data(data_length=200)
predictor.preprocess_data()
rul_predictions, uncertainties = predictor.predict_rul()
metrics = predictor.evaluate_performance()
print(f"MAE: {metrics['mae']:.2f} hours")

predictor.visualize_results(save_path="figures/run.png")
```

실시간 1스텝 업데이트:

```python
new_sensor_data = {
    "temperature": 75.0, "vibration": 1.2,
    "current": 105.0, "voltage": 395.0, "power_output": 1450.0,
}
rul, std = predictor.real_time_prediction(new_sensor_data)
print(f"현재 RUL: {rul:.1f} ± {std:.1f} h")
```

---

## CLI 옵션 요약 (`backend/main.py`)

| 옵션 | 설명 | 기본값 |
|------|------|--------|
| `--mode`               | `single` / `comparison` / `analysis` / `demo` | `single` |
| `--data-source`        | `simulation` / `file` | `simulation` |
| `--data-file`          | CSV/Excel 입력 경로 | `None` |
| `--data-length`        | 시뮬레이션 길이 | `200` |
| `--turbine-id`         | 단일 모드 터빈 ID | `1` |
| `--turbine-ids`        | 비교 모드 터빈 ID 목록 | `1 2 3` |
| `--filter-type`        | `basic` / `adaptive` / `multi_model` | `basic` |
| `--n-particles`        | 파티클 수 | `1000` |
| `--process-noise`      | 공정 노이즈 | `5.0` |
| `--measurement-noise`  | 관측 노이즈 | `0.1` |
| `--degradation-model`  | `linear` / `exponential` / `weibull` | `linear` |
| `--observation-model`  | `linear` / `exponential` | `linear` |
| `--initial-rul-min/max`| 초기 RUL 범위 | `400 / 500` |
| `--save-results`       | CSV/Excel/JSON 저장 | `True` |
| `--save-figures`       | 그림 저장 | `True` |
| `--show-plots`         | matplotlib 화면 표시 | `True` |
| `--output-dir`         | 출력 디렉터리 | `results` |

---

## 트러블슈팅

- **메모리 부족** — `--n-particles 500`, `--data-length 100` 처럼 줄여서 실행
- **수렴이 느리거나 발산함** — `--process-noise 3.0`, `--measurement-noise 0.05`
  로 노이즈 조정. 적응형 필터는 ESS 임계값으로 자동 조절
- **CORS 오류** — Vite 개발 서버는 기본 `http://localhost:5173` 만 허용됩니다.
  다른 포트를 쓰려면 `backend/app/main.py` 의 CORS 설정을 갱신하세요
- **포트 충돌** — `uvicorn ... --port 8001` 로 변경 후 `frontend/vite.config.ts`
  의 프록시 `target` 도 동일하게 수정
- **DB 잠김** — SQLite는 WAL 모드라도 동시 쓰기에는 약합니다. 테스트에서는
  `db.set_db_path(...)` 로 별도 파일을 사용
- **헤드리스 환경에서 그림 저장 오류** — API 서버는 `matplotlib.use("Agg")`
  로 강제되지만, CLI 사용 시 디스플레이가 없으면
  `MPLBACKEND=Agg python main.py ...` 처럼 환경변수로 지정

---

## 라이선스

이 프로젝트는 [LICENSE](LICENSE) 파일의 조건을 따릅니다.
