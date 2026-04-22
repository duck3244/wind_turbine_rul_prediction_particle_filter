"""
Particle Filter for RUL Prediction Module
RUL 예측을 위한 Particle Filter 알고리즘 구현
"""

import threading
import numpy as np
from scipy.stats import norm
from numpy.random import uniform, randn
from typing import Callable, Dict, Tuple, List, Optional
import logging

from config import DegradationConfig

# 로깅 설정
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

_DEFAULT_DEGRADATION = DegradationConfig()


class ParticleFilterRUL:
    """
    Particle Filter를 사용한 풍력 터빈 RUL 예측 클래스
    """
    
    def __init__(self, 
                 n_particles: int = 1000, 
                 process_noise: float = 0.1, 
                 measurement_noise: float = 0.05,
                 resample_threshold: float = 0.5):
        """
        Particle Filter 초기화
        
        Args:
            n_particles: 파티클 개수
            process_noise: 프로세스 노이즈 표준편차
            measurement_noise: 측정 노이즈 표준편차
            resample_threshold: 리샘플링 임계값 (ESS 기준)
        """
        self.n_particles = n_particles
        self.process_noise = process_noise
        self.measurement_noise = measurement_noise
        self.resample_threshold = resample_threshold
        
        # Particle과 가중치 초기화
        self.particles = None
        self.weights = None
        
        # 결과 저장용 리스트
        self.rul_estimates = []
        self.uncertainties = []
        self.effective_sample_sizes = []
        self.resampling_history = []
        
        logger.info(f"Particle Filter 초기화: {n_particles} particles")
        
    def initialize_particles(self, 
                           initial_rul_range: Tuple[float, float] = (100, 500),
                           distribution: str = 'uniform') -> None:
        """
        Particle 초기화
        
        Args:
            initial_rul_range: 초기 RUL 범위 (min, max)
            distribution: 초기 분포 ('uniform' 또는 'normal')
        """
        if distribution == 'uniform':
            self.particles = uniform(initial_rul_range[0], initial_rul_range[1], self.n_particles)
        elif distribution == 'normal':
            mean = np.mean(initial_rul_range)
            std = (initial_rul_range[1] - initial_rul_range[0]) / 6  # 3-sigma rule
            self.particles = np.random.normal(mean, std, self.n_particles)
            self.particles = np.clip(self.particles, initial_rul_range[0], initial_rul_range[1])
        else:
            raise ValueError("distribution은 'uniform' 또는 'normal'이어야 합니다.")
            
        self.weights = np.ones(self.n_particles) / self.n_particles
        
        logger.info(f"Particles 초기화 완료: 범위 {initial_rul_range}, 분포 {distribution}")
        
    def predict(self, dt: float = 1.0, degradation_model: str = 'linear') -> None:
        """
        Prediction 단계: 시간에 따른 RUL 감소 모델링
        
        Args:
            dt: 시간 간격
            degradation_model: degradation 모델 ('linear', 'exponential', 'weibull')
        """
        cfg = _DEFAULT_DEGRADATION

        if degradation_model == 'linear':
            # 선형 degradation: 일정한 비율로 감소
            self.particles -= cfg.linear_rate * dt

        elif degradation_model == 'exponential':
            # 지수적 degradation: 시간이 지날수록 가속화 (RUL이 낮을수록 빠름)
            degradation_rate = cfg.exp_base_rate + cfg.exp_scale * (cfg.max_rul - self.particles)
            self.particles -= degradation_rate * dt

        elif degradation_model == 'weibull':
            # Weibull degradation: 초기에는 느리게, 나중에는 빠르게
            beta = cfg.weibull_beta
            eta = cfg.weibull_eta
            hazard_rate = (beta / eta) * ((cfg.max_rul - self.particles) / eta) ** (beta - 1)
            self.particles -= hazard_rate * dt

        else:
            raise ValueError("지원되지 않는 degradation 모델입니다.")
        
        # Process noise 추가
        self.particles += randn(self.n_particles) * self.process_noise
        
        # RUL은 0 이하로 내려갈 수 없음
        self.particles = np.maximum(self.particles, 0.0)
        
    def update(self, health_index: float, observation_model: str = 'linear') -> None:
        """
        Update 단계: 관측된 건강 지수를 바탕으로 weight 업데이트
        
        Args:
            health_index: 관측된 건강 지수 (0-1)
            observation_model: 관측 모델 ('linear', 'exponential')
        """
        cfg = _DEFAULT_DEGRADATION

        if observation_model == 'linear':
            # 선형 관계: health_index가 높을수록 RUL이 낮음
            expected_rul = cfg.max_rul * (1 - health_index)

        elif observation_model == 'exponential':
            # 지수적 관계: health_index가 높아질수록 급격히 RUL 감소
            expected_rul = cfg.max_rul * np.exp(-cfg.exp_obs_decay * health_index)

        else:
            raise ValueError("지원되지 않는 관측 모델입니다.")
        
        # 측정 노이즈를 고려한 likelihood 계산 (로그 공간에서 계산하여 언더플로우 방지)
        measurement_std = self.measurement_noise * 100  # 절대값으로 변환
        log_likelihood = norm.logpdf(self.particles, expected_rul, measurement_std)

        # 로그 공간에서 weight 업데이트: log(w) += log(likelihood)
        # 현재 weights는 선형 공간이므로 로그 변환 후 합산
        with np.errstate(divide='ignore'):
            log_weights = np.log(self.weights) + log_likelihood

        # 수치 안정성을 위해 최대값을 빼준 뒤 지수화 (softmax trick)
        max_log_weight = np.max(log_weights)
        if not np.isfinite(max_log_weight):
            # 모든 likelihood가 사실상 0인 경우: 균등 분포로 복구
            logger.warning("모든 파티클의 likelihood가 0 — 균등 가중치로 복구")
            self.weights = np.ones(self.n_particles) / self.n_particles
            return

        shifted = log_weights - max_log_weight
        new_weights = np.exp(shifted)
        weight_sum = np.sum(new_weights)
        if weight_sum <= 0 or not np.isfinite(weight_sum):
            logger.warning("가중치 합이 비정상 — 균등 가중치로 복구")
            self.weights = np.ones(self.n_particles) / self.n_particles
            return

        self.weights = new_weights / weight_sum
        
    def resample(self, method: str = 'systematic') -> bool:
        """
        Resampling 단계: weight 기반으로 particle 재샘플링
        
        Args:
            method: 리샘플링 방법 ('systematic', 'multinomial', 'stratified')
            
        Returns:
            리샘플링 수행 여부
        """
        # Effective sample size 계산
        ess = self.calculate_ess()
        self.effective_sample_sizes.append(ess)
        
        # ESS가 임계값보다 낮으면 resampling 수행
        if ess < self.n_particles * self.resample_threshold:
            if method == 'systematic':
                indices = self._systematic_resample()
            elif method == 'multinomial':
                indices = self._multinomial_resample()
            elif method == 'stratified':
                indices = self._stratified_resample()
            else:
                raise ValueError("지원되지 않는 리샘플링 방법입니다.")
                
            # Particle과 weight 업데이트
            self.particles = self.particles[indices]
            self.weights.fill(1.0 / self.n_particles)
            
            self.resampling_history.append(True)
            return True
        else:
            self.resampling_history.append(False)
            return False
    
    def _systematic_resample(self) -> np.ndarray:
        """Systematic resampling"""
        positions = (np.arange(self.n_particles) + np.random.random()) / self.n_particles
        cumulative_sum = np.cumsum(self.weights)
        
        i, j = 0, 0
        indices = np.zeros(self.n_particles, dtype=int)
        
        while i < self.n_particles:
            if positions[i] < cumulative_sum[j]:
                indices[i] = j
                i += 1
            else:
                j += 1
                
        return indices
    
    def _multinomial_resample(self) -> np.ndarray:
        """Multinomial resampling"""
        return np.random.choice(self.n_particles, size=self.n_particles, p=self.weights)
    
    def _stratified_resample(self) -> np.ndarray:
        """Stratified resampling"""
        positions = (np.arange(self.n_particles) + np.random.random(self.n_particles)) / self.n_particles
        return np.searchsorted(np.cumsum(self.weights), positions)
    
    def calculate_ess(self) -> float:
        """
        Effective Sample Size 계산
        
        Returns:
            유효 샘플 크기
        """
        return 1.0 / np.sum(self.weights ** 2)
    
    def estimate(self) -> Tuple[float, float]:
        """
        현재 RUL 추정값과 불확실성 계산
        
        Returns:
            (RUL 추정값, 표준편차)
        """
        # 가중 평균으로 RUL 추정
        rul_estimate = np.average(self.particles, weights=self.weights)
        
        # 가중 분산으로 불확실성 계산
        rul_variance = np.average((self.particles - rul_estimate) ** 2, weights=self.weights)
        rul_std = np.sqrt(rul_variance)
        
        return rul_estimate, rul_std
    
    def get_confidence_interval(self, confidence: float = 0.95) -> Tuple[float, float]:
        """
        신뢰구간 계산
        
        Args:
            confidence: 신뢰도 (0-1)
            
        Returns:
            (하한, 상한)
        """
        alpha = 1 - confidence
        
        # 가중치를 고려한 quantile 계산
        sorted_indices = np.argsort(self.particles)
        sorted_particles = self.particles[sorted_indices]
        sorted_weights = self.weights[sorted_indices]
        
        cumulative_weights = np.cumsum(sorted_weights)
        
        lower_idx = np.searchsorted(cumulative_weights, alpha / 2)
        upper_idx = np.searchsorted(cumulative_weights, 1 - alpha / 2)
        
        lower_bound = sorted_particles[min(lower_idx, len(sorted_particles) - 1)]
        upper_bound = sorted_particles[min(upper_idx, len(sorted_particles) - 1)]
        
        return lower_bound, upper_bound
    
    def run_filter(self,
                   health_indices: List[float],
                   dt: float = 1.0,
                   degradation_model: str = 'linear',
                   observation_model: str = 'linear',
                   on_step: Optional[Callable[[int, Dict[str, float]], None]] = None,
                   cancel_event: Optional[threading.Event] = None) -> Tuple[np.ndarray, np.ndarray]:
        """
        전체 필터 실행.

        Args:
            health_indices: 건강 지수 시계열 데이터
            dt: 시간 간격
            degradation_model: degradation 모델
            observation_model: 관측 모델
            on_step: 각 스텝 완료 후 호출될 콜백 (step_index, payload).
                     payload: step, rul, std, ess, resampled, health_index, total.
                     필터 내부 루프에서 호출되므로 가볍게 유지해야 한다.
            cancel_event: set() 되면 루프를 조기 종료한다. 결과는 부분 시계열이 된다.

        Returns:
            (RUL 추정값들, 불확실성들) — 취소되었더라도 지금까지 계산된 분량만 반환.
        """
        self.rul_estimates = []
        self.uncertainties = []
        self.effective_sample_sizes = []
        self.resampling_history = []

        total = len(health_indices)
        logger.info(f"필터 실행 시작: {total} time steps")

        for i, health_index in enumerate(health_indices):
            if cancel_event is not None and cancel_event.is_set():
                logger.info("필터 실행 취소됨 (step %d/%d)", i, total)
                break

            # Prediction
            if i > 0:  # 첫 번째 스텝은 예측 없이 시작
                self.predict(dt, degradation_model)

            # Update
            self.update(health_index, observation_model)

            # Resample
            resampled = self.resample()

            # Estimate
            rul_est, rul_std = self.estimate()
            self.rul_estimates.append(rul_est)
            self.uncertainties.append(rul_std)

            if on_step is not None:
                ess = self.effective_sample_sizes[-1] if self.effective_sample_sizes else 0.0
                try:
                    on_step(i, {
                        "step": i,
                        "total": total,
                        "rul": float(rul_est),
                        "std": float(rul_std),
                        "ess": float(ess),
                        "resampled": bool(resampled),
                        "health_index": float(health_index),
                    })
                except Exception:  # 콜백 예외가 필터를 죽이지 않도록 보호
                    logger.exception("on_step callback raised")

            # 로깅 (매 50 스텝마다)
            if i % 50 == 0:
                ess = self.effective_sample_sizes[-1] if self.effective_sample_sizes else 0
                logger.info(f"Step {i}: RUL={rul_est:.1f}±{rul_std:.1f}, ESS={ess:.1f}, Resampled={resampled}")

        logger.info("필터 실행 완료")
        return np.array(self.rul_estimates), np.array(self.uncertainties)
    
    def get_filter_statistics(self) -> dict:
        """
        필터 실행 통계 정보 반환
        
        Returns:
            필터 통계 정보 딕셔너리
        """
        if not self.rul_estimates:
            return {}
        
        resampling_rate = np.mean(self.resampling_history) if self.resampling_history else 0
        avg_ess = np.mean(self.effective_sample_sizes) if self.effective_sample_sizes else 0
        
        return {
            'total_steps': len(self.rul_estimates),
            'resampling_rate': resampling_rate,
            'average_ess': avg_ess,
            'min_ess': np.min(self.effective_sample_sizes) if self.effective_sample_sizes else 0,
            'max_ess': np.max(self.effective_sample_sizes) if self.effective_sample_sizes else 0,
            'final_rul_estimate': self.rul_estimates[-1] if self.rul_estimates else 0,
            'final_uncertainty': self.uncertainties[-1] if self.uncertainties else 0,
            'average_uncertainty': np.mean(self.uncertainties) if self.uncertainties else 0
        }
    
    def reset(self) -> None:
        """필터 상태 초기화"""
        self.particles = None
        self.weights = None
        self.rul_estimates = []
        self.uncertainties = []
        self.effective_sample_sizes = []
        self.resampling_history = []
        
        logger.info("필터 상태 초기화 완료")


class AdaptiveParticleFilter(ParticleFilterRUL):
    """
    적응형 Particle Filter (파티클 수 동적 조정)
    """
    
    def __init__(self, 
                 initial_particles: int = 1000,
                 min_particles: int = 100,
                 max_particles: int = 5000,
                 **kwargs):
        """
        적응형 Particle Filter 초기화
        
        Args:
            initial_particles: 초기 파티클 개수
            min_particles: 최소 파티클 개수
            max_particles: 최대 파티클 개수
        """
        super().__init__(n_particles=initial_particles, **kwargs)
        self.min_particles = min_particles
        self.max_particles = max_particles
        self.adaptation_history = []
        
    def adapt_particle_number(self) -> None:
        """ESS 기반으로 파티클 수 동적 조정"""
        if not self.effective_sample_sizes:
            return
            
        current_ess = self.effective_sample_sizes[-1]
        current_n = self.n_particles
        
        # ESS가 너무 낮으면 파티클 수 증가
        if current_ess < current_n * 0.2:
            new_n = min(int(current_n * 1.5), self.max_particles)
        # ESS가 충분히 높으면 파티클 수 감소
        elif current_ess > current_n * 0.8:
            new_n = max(int(current_n * 0.8), self.min_particles)
        else:
            new_n = current_n
            
        if new_n != current_n:
            self._resize_particles(new_n)
            self.adaptation_history.append((len(self.rul_estimates), current_n, new_n))
            logger.info(f"파티클 수 조정: {current_n} -> {new_n}")
    
    def _resize_particles(self, new_n: int) -> None:
        """파티클 수 조정"""
        if new_n > self.n_particles:
            # 파티클 증가: 기존 파티클에 노이즈 추가하여 복제
            additional_particles = new_n - self.n_particles
            indices = np.random.choice(self.n_particles, additional_particles, p=self.weights)
            new_particles = self.particles[indices] + np.random.normal(0, self.process_noise, additional_particles)
            
            self.particles = np.concatenate([self.particles, new_particles])
            new_weights = np.ones(new_n) / new_n
            self.weights = new_weights
            
        elif new_n < self.n_particles:
            # 파티클 감소: 가중치 기반 선택 (0가중치가 많을 때를 대비해 replace=True)
            indices = np.random.choice(self.n_particles, new_n, p=self.weights, replace=True)
            self.particles = self.particles[indices]
            self.weights = np.ones(new_n) / new_n
            
        self.n_particles = new_n


class MultiModelParticleFilter:
    """
    다중 모델 Particle Filter (여러 degradation 모델 동시 사용)
    """
    
    def __init__(self, 
                 models: List[str] = ['linear', 'exponential'],
                 n_particles_per_model: int = 500,
                 process_noise: float = 0.1,
                 measurement_noise: float = 0.05,
                 resample_threshold: float = 0.5):
        """
        다중 모델 Particle Filter 초기화

        Args:
            models: 사용할 degradation 모델 리스트
            n_particles_per_model: 모델당 파티클 개수
            process_noise: 프로세스 노이즈
            measurement_noise: 측정 노이즈
            resample_threshold: 리샘플링 임계값
        """
        self.models = models
        self.n_models = len(models)
        self.filters = {}
        self.model_weights = np.ones(self.n_models) / self.n_models

        # 각 모델별로 필터 생성
        for model in models:
            self.filters[model] = ParticleFilterRUL(
                n_particles=n_particles_per_model,
                process_noise=process_noise,
                measurement_noise=measurement_noise,
                resample_threshold=resample_threshold
            )

        self.combined_estimates = []
        self.model_weight_history = []

        logger.info(f"다중 모델 Particle Filter 초기화: {len(models)} models, {n_particles_per_model} particles/model")

    def initialize_all_filters(self, **kwargs) -> None:
        """모든 필터 초기화"""
        for filter_obj in self.filters.values():
            filter_obj.initialize_particles(**kwargs)

    def run_combined_filter(self, health_indices: List[float], **kwargs) -> Tuple[np.ndarray, np.ndarray]:
        """
        다중 모델 필터 실행

        Args:
            health_indices: 건강 지수 시계열
            **kwargs: 추가 파라미터 (degradation_model 제외)

        Returns:
            (결합된 RUL 추정값들, 불확실성들)
        """
        model_results = {}

        # kwargs에서 degradation_model 제거 (각 모델별로 설정하므로)
        filter_kwargs = {k: v for k, v in kwargs.items() if k != 'degradation_model'}

        # 각 모델별로 필터 실행
        for model, filter_obj in self.filters.items():
            logger.info(f"모델 실행 중: {model}")
            rul_est, rul_std = filter_obj.run_filter(
                health_indices, degradation_model=model, **filter_kwargs)
            model_results[model] = (rul_est, rul_std)

        # 모델 가중치 업데이트 및 결합
        self.combined_estimates = []
        combined_uncertainties = []

        for i in range(len(health_indices)):
            # 각 시점에서 모델 성능 평가 (likelihood 기반)
            if i > 10:  # 충분한 데이터가 쌓인 후 평가
                self._update_model_weights(model_results, i)

            # 가중 평균으로 결합
            combined_rul = 0
            combined_var = 0

            for j, model in enumerate(self.models):
                rul_est = model_results[model][0][i]
                rul_std = model_results[model][1][i]

                combined_rul += self.model_weights[j] * rul_est
                combined_var += self.model_weights[j] * (rul_std**2 + rul_est**2)

            combined_var -= combined_rul**2  # Var(X) = E[X²] - E[X]²
            combined_std = np.sqrt(max(0, combined_var))

            self.combined_estimates.append(combined_rul)
            combined_uncertainties.append(combined_std)
            self.model_weight_history.append(self.model_weights.copy())

        logger.info(f"다중 모델 필터 실행 완료, 최종 가중치: {dict(zip(self.models, self.model_weights))}")
        return np.array(self.combined_estimates), np.array(combined_uncertainties)

    def _update_model_weights(self, model_results: dict, current_step: int) -> None:
        """모델 가중치 업데이트 (최근 성능 기반)"""
        window_size = 10
        start_idx = max(0, current_step - window_size)

        model_scores = []

        for model in self.models:
            rul_estimates = model_results[model][0][start_idx:current_step]
            uncertainties = model_results[model][1][start_idx:current_step]

            # 성능 점수 계산 (낮은 불확실성과 안정성 고려)
            stability_score = 1.0 / (1.0 + np.std(rul_estimates))
            uncertainty_score = 1.0 / (1.0 + np.mean(uncertainties))
            total_score = stability_score * uncertainty_score

            model_scores.append(total_score)

        # 소프트맥스로 가중치 정규화
        model_scores = np.array(model_scores)
        exp_scores = np.exp(model_scores - np.max(model_scores))
        self.model_weights = exp_scores / np.sum(exp_scores)


if __name__ == "__main__":
    # 테스트 코드
    print("=== Particle Filter 테스트 ===")

    # 기본 필터 테스트
    pf = ParticleFilterRUL(n_particles=1000)
    pf.initialize_particles((400, 500))

    # 간단한 health index 시계열 생성
    health_indices = np.linspace(0, 0.8, 100)

    # 필터 실행
    rul_estimates, uncertainties = pf.run_filter(health_indices)

    print(f"최종 RUL 추정: {rul_estimates[-1]:.1f} ± {uncertainties[-1]:.1f}")

    # 필터 통계
    stats = pf.get_filter_statistics()
    print(f"리샘플링 비율: {stats['resampling_rate']:.2f}")
    print(f"평균 ESS: {stats['average_ess']:.1f}")

    # 적응형 필터 테스트
    print("\n=== 적응형 Particle Filter 테스트 ===")
    apf = AdaptiveParticleFilter(initial_particles=500)
    apf.initialize_particles((400, 500))
    rul_estimates_adaptive, _ = apf.run_filter(health_indices)
    print(f"적응형 필터 최종 파티클 수: {apf.n_particles}")

    # 다중 모델 필터 테스트
    print("\n=== 다중 모델 Particle Filter 테스트 ===")
    mmpf = MultiModelParticleFilter(models=['linear', 'exponential'])
    mmpf.initialize_all_filters(initial_rul_range=(400, 500))
    combined_rul, combined_std = mmpf.run_combined_filter(health_indices)
    print(f"다중 모델 최종 RUL: {combined_rul[-1]:.1f} ± {combined_std[-1]:.1f}")
    print(f"최종 모델 가중치: {dict(zip(mmpf.models, mmpf.model_weights))}")