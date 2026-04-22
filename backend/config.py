"""
Central hyperparameter configuration.

기존에 main.py / particle_filter.py / rul_predictor.py에 흩어져 있던
매직 넘버 및 기본 파라미터 값들을 한 곳에 모은다.

사용 예:
    from config import FilterConfig, DegradationConfig
    cfg = FilterConfig()
    pf = ParticleFilterRUL(
        n_particles=cfg.n_particles,
        process_noise=cfg.process_noise,
        ...
    )
"""

from dataclasses import dataclass, field, asdict
from typing import List, Tuple


@dataclass
class FilterConfig:
    """Particle Filter 하이퍼파라미터."""
    n_particles: int = 1000
    process_noise: float = 5.0
    measurement_noise: float = 0.1
    resample_threshold: float = 0.5
    initial_rul_range: Tuple[float, float] = (400.0, 500.0)


@dataclass
class AdaptiveFilterConfig(FilterConfig):
    """Adaptive Particle Filter 전용 설정."""
    min_particles: int = 100
    max_particles: int = 5000
    # ESS 기반 파티클 수 조정 임계값 (비율)
    ess_low_ratio: float = 0.2
    ess_high_ratio: float = 0.8


@dataclass
class MultiModelConfig:
    """다중 모델 Particle Filter 전용 설정."""
    models: List[str] = field(default_factory=lambda: ["linear", "exponential"])
    n_particles_per_model: int = 500
    process_noise: float = 5.0
    measurement_noise: float = 0.1
    resample_threshold: float = 0.5


@dataclass
class DegradationConfig:
    """열화 모델에서 사용되는 물리 상수들."""
    # 최대 잔여 수명 (시간). 시뮬레이션과 관측 모델 양쪽에서 공유.
    max_rul: float = 500.0
    # linear degradation rate (시간당 RUL 감소분)
    linear_rate: float = 1.0
    # exponential degradation 파라미터
    exp_base_rate: float = 0.5
    exp_scale: float = 0.01
    # Weibull degradation 파라미터
    weibull_beta: float = 2.0
    weibull_eta: float = 300.0
    # 관측 모델의 exponential 감쇠 계수 (exp(-k * health_index))
    exp_obs_decay: float = 3.0


@dataclass
class PreprocessConfig:
    """데이터 전처리 설정."""
    smoothing_window: int = 5
    outlier_threshold: float = 3.0


@dataclass
class DataConfig:
    """시뮬레이션 데이터 생성 설정."""
    data_length: int = 1000
    seed: int = 42


@dataclass
class RunConfig:
    """전체 실행 설정 (CLI 기본값과 동기화)."""
    turbine_id: int = 1
    filter: FilterConfig = field(default_factory=FilterConfig)
    degradation: DegradationConfig = field(default_factory=DegradationConfig)
    preprocess: PreprocessConfig = field(default_factory=PreprocessConfig)
    data: DataConfig = field(default_factory=DataConfig)

    def to_dict(self) -> dict:
        return asdict(self)
