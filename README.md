# Wind Turbine RUL Prediction with Particle Filter

풍력 터빈의 잔여 수명(Remaining Useful Life, RUL)을 Particle Filter를 사용하여 예측하는 프로젝트입니다.

## 🚀 주요 기능

- **데이터 시뮬레이션**: 풍력 터빈 센서 데이터 생성 및 건강 지수 계산
- **Particle Filter 구현**: 기본, 적응형, 다중 모델 필터 지원
- **RUL 예측**: 실시간 잔여 수명 예측 및 불확실성 정량화
- **성능 평가**: 종합적인 예측 성능 분석 및 비교
- **시각화**: 직관적인 결과 시각화 및 리포트 생성

## 📁 프로젝트 구조

```
wind-turbine-rul-prediction/
├── data_loader.py          # 데이터 로더 및 전처리
├── particle_filter.py      # Particle Filter 알고리즘 구현
├── rul_predictor.py        # RUL 예측 메인 클래스
├── evaluation.py           # 성능 평가 및 분석
├── main.py                 # 메인 실행 스크립트
├── requirements.txt        # 필요한 패키지 목록
├── README.md              # 프로젝트 문서
├── results/               # 결과 저장 디렉터리
├── models/                # 모델 저장 디렉터리
├── reports/               # 리포트 저장 디렉터리
└── figures/               # 그래프 저장 디렉터리
```

## 🛠️ 설치 및 설정

### 필요 조건
- Python 3.8 이상
- 필수 패키지 (requirements.txt 참조)

### 설치 방법

1. **가상환경 생성 (권장)**
```bash
python -m venv rul_env
source rul_env/bin/activate  # Linux/Mac
# 또는
rul_env\Scripts\activate     # Windows
```

2. **패키지 설치**
```bash
pip install -r requirements.txt
```

## 🚀 사용 방법

### 1. 기본 데모 실행
```bash
python main.py --mode demo
```

### 2. 단일 RUL 예측
```bash
python main.py --mode single --turbine-id 1 --filter-type basic --n-particles 1000
```

### 3. 모델 비교 분석
```bash
python main.py --mode comparison --data-length 200 --save-results
```

### 4. 파라미터 분석
```bash
python main.py --mode analysis --turbine-id 1
```

### 5. 실제 데이터 사용
```bash
python main.py --mode single --data-source file --data-file your_data.csv
```

## 📊 알고리즘 설명

### Particle Filter
본 프로젝트는 Sequential Importance Resampling (SIR) Particle Filter를 기반으로 합니다:

1. **Prediction**: 시간에 따른 RUL 감소 모델링
2. **Update**: 센서 데이터 기반 가중치 업데이트
3. **Resampling**: 효과적 샘플 크기(ESS) 기반 재샘플링

### 지원 모델

#### 1. Basic Particle Filter (`ParticleFilterRUL`)
- 표준 SIR 알고리즘
- 고정된 파티클 수
- 다양한 degradation 모델 지원

#### 2. Adaptive Particle Filter (`AdaptiveParticleFilter`)
- 동적 파티클 수 조정
- ESS 기반 자동 최적화
- 계산 효율성 개선

#### 3. Multi-Model Particle Filter (`MultiModelParticleFilter`)
- 여러 degradation 모델 동시 사용
- 모델 가중치 자동 조정
- 모델 불확실성 고려

## 📈 성능 지표

### 기본 지표
- **MAE**: 평균 절대 오차
- **RMSE**: 평균 제곱근 오차
- **MAPE**: 평균 절대 백분율 오차
- **R²**: 결정계수

### 정확도 지표
- **Accuracy@Xh**: X시간 이내 예측 정확도
- **Critical Period Performance**: 위험 구간 성능

### 시간적 지표
- **Prediction Stability**: 예측 안정성
- **Trend Correlation**: 추세 일치도
- **Early Warning Performance**: 조기 경고 성능

### 불확실성 지표
- **Coverage Rate**: 신뢰구간 적중률
- **Uncertainty Efficiency**: 불확실성 효율성
- **Uncertainty-Error Correlation**: 불확실성-오차 상관관계

## 💡 사용 예제

### Python 스크립트에서 직접 사용

```python
from rul_predictor import RULPredictor

# 예측기 초기화
predictor = RULPredictor(
    turbine_id=1,
    filter_type='basic',
    filter_params={'n_particles': 1000, 'process_noise': 5.0}
)

# 데이터 로딩 및 전처리
sensor_data = predictor.load_data(data_length=200)
predictor.preprocess_data()

# RUL 예측
rul_predictions, uncertainties = predictor.predict_rul()

# 성능 평가
performance = predictor.evaluate_performance()
print(f"MAE: {performance['mae']:.2f} hours")

# 결과 시각화
predictor.visualize_results()
```

### 실시간 예측

```python
# 새로운 센서 데이터로 실시간 예측
new_sensor_data = {
    'temperature': 75.0,
    'vibration': 1.2,
    'current': 105.0,
    'voltage': 395.0,
    'power_output': 1450.0
}

rul_estimate, uncertainty = predictor.real_time_prediction(new_sensor_data)
print(f"현재 RUL: {rul_estimate:.1f} ± {uncertainty:.1f} hours")
```

## 📋 명령행 옵션

### 주요 옵션

| 옵션 | 설명 | 기본값 |
|------|------|--------|
| `--mode` | 실행 모드 (single/comparison/analysis/demo) | single |
| `--filter-type` | 필터 타입 (basic/adaptive/multi_model) | basic |
| `--n-particles` | 파티클 개수 | 1000 |
| `--data-length` | 시뮬레이션 데이터 길이 | 200 |
| `--process-noise` | 프로세스 노이즈 | 5.0 |
| `--measurement-noise` | 측정 노이즈 | 0.1 |

### 고급 옵션

| 옵션 | 설명 | 기본값 |
|------|------|--------|
| `--degradation-model` | Degradation 모델 (linear/exponential/weibull) | linear |
| `--observation-model` | 관측 모델 (linear/exponential) | linear |
| `--initial-rul-min` | 초기 RUL 최소값 | 400 |
| `--initial-rul-max` | 초기 RUL 최대값 | 500 |

## 📊 결과 출력

### 생성되는 파일

1. **결과 파일**: `results/rul_results_[turbine_id]_[timestamp].csv`
2. **모델 파일**: `models/rul_model_[turbine_id]_[timestamp].pkl`
3. **리포트 파일**: `reports/rul_report_[turbine_id]_[timestamp].txt`
4. **그래프 파일**: `figures/prediction_[turbine_id]_[timestamp].png`

### 시각화 내용

- 센서 데이터 시계열
- 건강 지수 변화
- RUL 예측 결과 (신뢰구간 포함)
- 예측 오차 분석
- 불확실성 변화
- 성능 지표 요약

## 🔧 커스터마이징

### 새로운 Degradation 모델 추가

```python
# particle_filter.py의 predict 메서드에 추가
def predict(self, dt=1.0, degradation_model='custom'):
    if degradation_model == 'custom':
        # 사용자 정의 degradation 로직
        custom_degradation_rate = self._calculate_custom_rate()
        self.particles -= custom_degradation_rate * dt
```

### 새로운 센서 추가

```python
# data_loader.py의 simulate_sensor_data 메서드 수정
def simulate_sensor_data(self):
    # 기존 센서들...
    new_sensor = self._simulate_new_sensor()
    data['new_sensor'] = new_sensor
```

## 🐛 트러블슈팅

### 일반적인 문제

1. **메모리 부족**
   - 파티클 수 감소: `--n-particles 500`
   - 데이터 길이 단축: `--data-length 100`

2. **느린 실행 속도**
   - Numba 설치: `pip install numba`
   - 멀티프로세싱 활용 (코드 수정 필요)

3. **수렴하지 않는 필터**
   - 프로세스 노이즈 조정: `--process-noise 3.0`
   - 측정 노이즈 조정: `--measurement-noise 0.05`

### 로그 확인

실행 중 생성되는 `rul_prediction.log` 파일에서 상세한 실행 정보를 확인할 수 있습니다.

---