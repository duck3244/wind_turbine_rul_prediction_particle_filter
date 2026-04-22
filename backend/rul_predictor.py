"""
RUL Predictor Module
Particle Filter를 사용한 풍력 터빈 RUL 예측 메인 클래스
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from typing import Dict, List, Tuple, Optional, Any
import logging
import pickle
import json
from datetime import datetime, timedelta

from data_loader import WindTurbineDataLoader
from particle_filter import ParticleFilterRUL, AdaptiveParticleFilter, MultiModelParticleFilter
from config import DegradationConfig

# 로깅 설정
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class RULPredictor:
    """
    풍력 터빈 RUL 예측 메인 클래스
    데이터 로딩, 전처리, 필터링, 예측, 평가를 통합 관리
    """
    
    def __init__(self, 
                 turbine_id: int = 1,
                 filter_type: str = 'basic',
                 filter_params: Optional[Dict] = None):
        """
        RUL 예측기 초기화
        
        Args:
            turbine_id: 터빈 식별번호
            filter_type: 필터 타입 ('basic', 'adaptive', 'multi_model')
            filter_params: 필터 파라미터 딕셔너리
        """
        self.turbine_id = turbine_id
        self.filter_type = filter_type
        self.filter_params = filter_params or {}
        
        # 데이터 로더 초기화
        self.data_loader = WindTurbineDataLoader(turbine_id=turbine_id)
        
        # 필터 초기화
        self.filter = self._initialize_filter()
        
        # 결과 저장용
        self.sensor_data = None
        self.health_indices = None
        self.rul_predictions = None
        self.uncertainties = None
        self.true_rul = None
        
        # 성능 평가 결과
        self.performance_metrics = {}
        
        logger.info(f"RUL 예측기 초기화 완료: Turbine {turbine_id}, Filter {filter_type}")
    
    def _initialize_filter(self):
        """필터 타입에 따른 초기화"""
        try:
            if self.filter_type == 'basic':
                logger.info(f"Basic 필터 초기화 중... 파라미터: {self.filter_params}")
                return ParticleFilterRUL(**self.filter_params)

            elif self.filter_type == 'adaptive':
                logger.info(f"Adaptive 필터 초기화 중... 파라미터: {self.filter_params}")
                # AdaptiveParticleFilter의 생성자 시그니처에 맞게 파라미터 매핑
                adaptive_params = {}

                # 파라미터 매핑
                if 'initial_particles' in self.filter_params:
                    adaptive_params['initial_particles'] = self.filter_params['initial_particles']
                elif 'n_particles' in self.filter_params:
                    adaptive_params['initial_particles'] = self.filter_params['n_particles']

                if 'min_particles' in self.filter_params:
                    adaptive_params['min_particles'] = self.filter_params['min_particles']

                if 'max_particles' in self.filter_params:
                    adaptive_params['max_particles'] = self.filter_params['max_particles']

                if 'process_noise' in self.filter_params:
                    adaptive_params['process_noise'] = self.filter_params['process_noise']

                if 'measurement_noise' in self.filter_params:
                    adaptive_params['measurement_noise'] = self.filter_params['measurement_noise']

                if 'resample_threshold' in self.filter_params:
                    adaptive_params['resample_threshold'] = self.filter_params['resample_threshold']

                logger.info(f"매핑된 Adaptive 파라미터: {adaptive_params}")
                return AdaptiveParticleFilter(**adaptive_params)

            elif self.filter_type == 'multi_model':
                logger.info(f"Multi-model 필터 초기화 중... 파라미터: {self.filter_params}")
                # MultiModelParticleFilter의 생성자 시그니처에 맞게 파라미터 매핑
                multi_params = {}

                if 'models' in self.filter_params:
                    multi_params['models'] = self.filter_params['models']

                if 'n_particles_per_model' in self.filter_params:
                    multi_params['n_particles_per_model'] = self.filter_params['n_particles_per_model']

                if 'process_noise' in self.filter_params:
                    multi_params['process_noise'] = self.filter_params['process_noise']

                if 'measurement_noise' in self.filter_params:
                    multi_params['measurement_noise'] = self.filter_params['measurement_noise']

                if 'resample_threshold' in self.filter_params:
                    multi_params['resample_threshold'] = self.filter_params['resample_threshold']

                logger.info(f"매핑된 Multi-model 파라미터: {multi_params}")
                return MultiModelParticleFilter(**multi_params)

            else:
                raise ValueError(f"지원되지 않는 필터 타입: {self.filter_type}")

        except Exception as e:
            logger.error(f"필터 초기화 중 오류: {e}")
            logger.error(f"필터 타입: {self.filter_type}")
            logger.error(f"전달된 파라미터: {self.filter_params}")
            raise

    def load_data(self,
                  data_source: str = 'simulation',
                  file_path: Optional[str] = None,
                  data_length: int = 1000) -> pd.DataFrame:
        """
        데이터 로딩

        Args:
            data_source: 데이터 소스 ('simulation' 또는 'file')
            file_path: 파일 경로 (data_source='file'인 경우)
            data_length: 시뮬레이션 데이터 길이

        Returns:
            로딩된 센서 데이터
        """
        if data_source == 'simulation':
            self.data_loader.data_length = data_length
            self.sensor_data = self.data_loader.simulate_sensor_data()
            logger.info(f"시뮬레이션 데이터 생성 완료: {data_length} samples")

        elif data_source == 'file':
            if not file_path:
                raise ValueError("파일 경로를 지정해야 합니다.")
            self.sensor_data = self._load_from_file(file_path)
            logger.info(f"파일에서 데이터 로딩 완료: {file_path}")

        else:
            raise ValueError("data_source는 'simulation' 또는 'file'이어야 합니다.")

        # 건강 지수 계산
        self.health_indices = self.data_loader.get_health_index(self.sensor_data)
        self.true_rul = self.sensor_data['rul'].values if 'rul' in self.sensor_data.columns else None

        return self.sensor_data

    def _load_from_file(self, file_path: str) -> pd.DataFrame:
        """파일에서 데이터 로딩"""
        try:
            if file_path.endswith('.csv'):
                data = pd.read_csv(file_path)
            elif file_path.endswith(('.xlsx', '.xls')):
                data = pd.read_excel(file_path)
            else:
                raise ValueError("지원되지 않는 파일 형식")

            # 필수 컬럼 확인
            required_columns = ['temperature', 'vibration', 'current', 'voltage', 'power_output']
            missing_columns = [col for col in required_columns if col not in data.columns]

            if missing_columns:
                raise ValueError(f"필수 컬럼이 누락되었습니다: {missing_columns}")

            return data

        except Exception as e:
            logger.error(f"데이터 로딩 오류: {e}")
            raise

    def preprocess_data(self,
                       smoothing_window: int = 5,
                       outlier_threshold: float = 3.0) -> None:
        """
        데이터 전처리

        Args:
            smoothing_window: 평활화 윈도우 크기
            outlier_threshold: 이상치 임계값 (Z-score)
        """
        if self.sensor_data is None:
            raise ValueError("먼저 데이터를 로딩해야 합니다.")

        # 이상치 제거
        self._remove_outliers(outlier_threshold)

        # 평활화
        self._smooth_data(smoothing_window)

        # 건강 지수 재계산
        self.health_indices = self.data_loader.get_health_index(self.sensor_data)

        logger.info("데이터 전처리 완료")

    def _remove_outliers(self, threshold: float) -> None:
        """이상치 제거 (Z-score 기반)"""
        for feature in self.data_loader.features:
            if feature in self.sensor_data.columns:
                z_scores = np.abs((self.sensor_data[feature] - self.sensor_data[feature].mean())
                                / self.sensor_data[feature].std())
                outliers = z_scores > threshold

                if outliers.any():
                    # 이상치를 이전 값으로 대체
                    self.sensor_data.loc[outliers, feature] = self.sensor_data[feature].shift(1)[outliers]
                    logger.info(f"{feature}: {outliers.sum()}개 이상치 제거")

    def _smooth_data(self, window: int) -> None:
        """데이터 평활화 (이동평균)"""
        for feature in self.data_loader.features:
            if feature in self.sensor_data.columns:
                self.sensor_data[feature] = self.sensor_data[feature].rolling(
                    window=window, center=True, min_periods=1).mean()

    def predict_rul(self,
                   initial_rul_range: Tuple[float, float] = (400, 500),
                   **filter_kwargs) -> Tuple[np.ndarray, np.ndarray]:
        """
        RUL 예측 실행

        Args:
            initial_rul_range: 초기 RUL 범위
            **filter_kwargs: 필터 실행 추가 파라미터

        Returns:
            (RUL 예측값들, 불확실성들)
        """
        if self.health_indices is None:
            raise ValueError("먼저 데이터를 로딩해야 합니다.")

        # 필터 초기화
        if hasattr(self.filter, 'initialize_particles'):
            self.filter.initialize_particles(initial_rul_range)
        else:  # MultiModelParticleFilter
            self.filter.initialize_all_filters(initial_rul_range=initial_rul_range)

        # 예측 실행
        if isinstance(self.filter, MultiModelParticleFilter):
            self.rul_predictions, self.uncertainties = self.filter.run_combined_filter(
                self.health_indices, **filter_kwargs)
        else:
            self.rul_predictions, self.uncertainties = self.filter.run_filter(
                self.health_indices, **filter_kwargs)

        logger.info("RUL 예측 완료")
        return self.rul_predictions, self.uncertainties

    def evaluate_performance(self) -> Dict[str, float]:
        """
        예측 성능 평가

        Returns:
            성능 지표 딕셔너리. true_rul이 없으면 불확실성 기반 지표만 반환.
        """
        if self.rul_predictions is None:
            raise ValueError("RUL 예측값이 없습니다. 먼저 predict_rul()을 호출하세요.")

        if self.true_rul is None:
            logger.warning("true_rul이 없어 불확실성 기반 지표만 계산합니다.")
            prediction_stability = 1.0 / (1.0 + np.std(np.diff(self.rul_predictions)))
            self.performance_metrics = {
                'mae': float('nan'),
                'rmse': float('nan'),
                'mape': float('nan'),
                'accuracy_5h': float('nan'),
                'accuracy_10h': float('nan'),
                'accuracy_25h': float('nan'),
                'accuracy_50h': float('nan'),
                'prediction_stability': prediction_stability,
                'correlation': float('nan'),
                'r2_score': float('nan'),
                'mean_uncertainty': float(np.mean(self.uncertainties)) if self.uncertainties is not None else float('nan'),
                'uncertainty_correlation': float('nan'),
                'critical_mae': float('nan'),
                'early_warning_accuracy': float('nan'),
                'overall_score': float('nan'),
            }
            return self.performance_metrics

        # 기본 성능 지표
        mae = np.mean(np.abs(self.rul_predictions - self.true_rul))
        rmse = np.sqrt(np.mean((self.rul_predictions - self.true_rul) ** 2))
        mape = np.mean(np.abs((self.rul_predictions - self.true_rul) / (self.true_rul + 1e-8))) * 100

        # 정확도 (특정 오차 범위 내)
        accuracy_5h = np.mean(np.abs(self.rul_predictions - self.true_rul) <= 5) * 100
        accuracy_10h = np.mean(np.abs(self.rul_predictions - self.true_rul) <= 10) * 100
        accuracy_25h = np.mean(np.abs(self.rul_predictions - self.true_rul) <= 25) * 100
        accuracy_50h = np.mean(np.abs(self.rul_predictions - self.true_rul) <= 50) * 100

        # 예측 안정성
        prediction_stability = 1.0 / (1.0 + np.std(np.diff(self.rul_predictions)))

        # 상관계수 계산 (NaN 방지)
        from scipy.stats import pearsonr
        try:
            correlation, _ = pearsonr(self.true_rul, self.rul_predictions)
            if np.isnan(correlation):
                correlation = 0.0
        except:
            correlation = 0.0

        # R² 계산
        try:
            ss_res = np.sum((self.true_rul - self.rul_predictions) ** 2)
            ss_tot = np.sum((self.true_rul - np.mean(self.true_rul)) ** 2)
            r2_score = 1 - (ss_res / (ss_tot + 1e-8))
            if np.isnan(r2_score) or np.isinf(r2_score):
                r2_score = 0.0
        except:
            r2_score = 0.0

        # 불확실성 관련 지표
        mean_uncertainty = np.mean(self.uncertainties)
        try:
            uncertainty_correlation = np.corrcoef(
                np.abs(self.rul_predictions - self.true_rul), self.uncertainties)[0, 1]
            if np.isnan(uncertainty_correlation):
                uncertainty_correlation = 0.0
        except:
            uncertainty_correlation = 0.0

        # 조기 경고 성능 (RUL < 50일 때)
        critical_mask = self.true_rul < 50
        if critical_mask.any():
            critical_mae = np.mean(np.abs(self.rul_predictions[critical_mask] - self.true_rul[critical_mask]))
            early_warning_accuracy = np.mean(
                np.abs(self.rul_predictions[critical_mask] - self.true_rul[critical_mask]) <= 10) * 100
        else:
            critical_mae = mae  # 대체값 사용
            early_warning_accuracy = 0.0

        # 종합 점수 계산
        overall_score = self._calculate_simple_overall_score(
            mae, rmse, accuracy_25h, r2_score, prediction_stability, correlation)

        self.performance_metrics = {
            'mae': mae,
            'rmse': rmse,
            'mape': mape,
            'accuracy_5h': accuracy_5h,
            'accuracy_10h': accuracy_10h,
            'accuracy_25h': accuracy_25h,
            'accuracy_50h': accuracy_50h,
            'prediction_stability': prediction_stability,
            'correlation': correlation,
            'r2_score': r2_score,
            'mean_uncertainty': mean_uncertainty,
            'uncertainty_correlation': uncertainty_correlation,
            'critical_mae': critical_mae,
            'early_warning_accuracy': early_warning_accuracy,
            'overall_score': overall_score
        }

        return self.performance_metrics

    def _calculate_simple_overall_score(self, mae, rmse, accuracy_25h, r2_score, stability, correlation):
        """간단한 종합 점수 계산"""
        try:
            # 각 지표를 0-100 범위로 정규화
            mae_score = max(0, 100 - mae)  # MAE가 낮을수록 좋음
            rmse_score = max(0, 100 - rmse)  # RMSE가 낮을수록 좋음
            accuracy_score = accuracy_25h  # 이미 0-100 범위
            r2_score_norm = max(0, r2_score * 100)  # R²를 0-100으로 변환
            stability_score = min(100, stability * 100)  # stability를 0-100으로 변환
            correlation_score = max(0, correlation * 100)  # correlation을 0-100으로 변환

            # 가중 평균 계산
            weights = [0.25, 0.2, 0.2, 0.15, 0.1, 0.1]  # 총합 = 1.0
            scores = [mae_score, rmse_score, accuracy_score, r2_score_norm, stability_score, correlation_score]

            overall = sum(w * s for w, s in zip(weights, scores))
            return max(0, min(100, overall))  # 0-100 범위로 클램핑
        except:
            return 50.0  # 기본값

    def visualize_results(self,
                         save_path: Optional[str] = None,
                         show_confidence: bool = True,
                         show_components: bool = True) -> None:
        """
        결과 시각화

        Args:
            save_path: 저장 경로
            show_confidence: 신뢰구간 표시 여부
            show_components: 구성 요소별 플롯 표시 여부
        """
        if self.sensor_data is None or self.rul_predictions is None:
            raise ValueError("시각화할 데이터가 없습니다.")

        # 그림 크기 조정
        n_rows = 4 if show_components else 2
        fig, axes = plt.subplots(n_rows, 2, figsize=(15, 4*n_rows))
        fig.suptitle(f'Wind Turbine {self.turbine_id} - RUL Prediction Results', fontsize=16)

        time_steps = self.sensor_data['timestamp'] if 'timestamp' in self.sensor_data.columns else np.arange(len(self.sensor_data))

        if show_components:
            # 센서 데이터
            axes[0, 0].plot(time_steps, self.sensor_data['temperature'], 'r-', label='Temperature', alpha=0.7)
            axes[0, 0].plot(time_steps, self.sensor_data['vibration'] * 50 + 50, 'orange', label='Vibration (scaled)', alpha=0.7)
            axes[0, 0].set_title('Sensor Data')
            axes[0, 0].set_ylabel('Values')
            axes[0, 0].legend()
            axes[0, 0].grid(True, alpha=0.3)

            # 전력 출력
            axes[0, 1].plot(time_steps, self.sensor_data['power_output'], 'purple', linewidth=2)
            axes[0, 1].set_title('Power Output')
            axes[0, 1].set_ylabel('Power (kW)')
            axes[0, 1].grid(True, alpha=0.3)

            # 건강 지수
            axes[1, 0].plot(time_steps, self.health_indices, 'red', linewidth=2)
            axes[1, 0].axhline(y=0.8, color='red', linestyle='--', alpha=0.5, label='Critical Level')
            axes[1, 0].set_title('Health Index')
            axes[1, 0].set_ylabel('Health Index (0-1)')
            axes[1, 0].legend()
            axes[1, 0].grid(True, alpha=0.3)

            # RUL 예측 결과
            rul_ax = axes[1, 1]
            error_ax = axes[2, 0]
            uncertainty_ax = axes[2, 1]

            # 필터 통계 (multi-model인 경우)
            if isinstance(self.filter, MultiModelParticleFilter):
                stats_ax = axes[3, 0]
                self._plot_model_weights(stats_ax, time_steps)
            else:
                stats_ax = axes[3, 0]
                self._plot_filter_stats(stats_ax, time_steps)

            # 성능 지표
            perf_ax = axes[3, 1]
            self._plot_performance_metrics(perf_ax)

        else:
            rul_ax = axes[0, 0]
            error_ax = axes[0, 1]
            uncertainty_ax = axes[1, 0]
            perf_ax = axes[1, 1]

        # RUL 예측 결과
        if self.true_rul is not None:
            rul_ax.plot(time_steps, self.true_rul, 'g-', linewidth=2, label='True RUL')
        rul_ax.plot(time_steps, self.rul_predictions, 'b--', linewidth=2, label='Predicted RUL')

        if show_confidence:
            rul_ax.fill_between(time_steps,
                               self.rul_predictions - 2*self.uncertainties,
                               self.rul_predictions + 2*self.uncertainties,
                               alpha=0.3, color='blue', label='95% Confidence')

        rul_ax.set_title('RUL Prediction')
        rul_ax.set_ylabel('RUL (hours)')
        rul_ax.legend()
        rul_ax.grid(True, alpha=0.3)

        # 예측 오차
        if self.true_rul is not None:
            prediction_error = np.abs(self.rul_predictions - self.true_rul)
            error_ax.plot(time_steps, prediction_error, 'r-', linewidth=2)
            error_ax.axhline(y=25, color='orange', linestyle='--', alpha=0.7, label='25h threshold')
            error_ax.axhline(y=50, color='red', linestyle='--', alpha=0.7, label='50h threshold')
            error_ax.set_title('Prediction Error')
            error_ax.set_ylabel('Absolute Error (hours)')
            error_ax.legend()
            error_ax.grid(True, alpha=0.3)

        # 불확실성
        uncertainty_ax.plot(time_steps, self.uncertainties, 'm-', linewidth=2)
        uncertainty_ax.set_title('Prediction Uncertainty')
        uncertainty_ax.set_ylabel('Uncertainty (std)')
        uncertainty_ax.grid(True, alpha=0.3)

        # 성능 지표
        if not show_components:
            self._plot_performance_metrics(perf_ax)

        # X축 레이블
        for ax in axes.flat:
            ax.set_xlabel('Time Steps')

        plt.tight_layout()

        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            logger.info(f"결과 저장: {save_path}")

        plt.show()

    def _plot_model_weights(self, ax, time_steps):
        """다중 모델 가중치 플롯"""
        if hasattr(self.filter, 'model_weight_history') and self.filter.model_weight_history:
            weight_history = np.array(self.filter.model_weight_history)
            for i, model in enumerate(self.filter.models):
                ax.plot(time_steps, weight_history[:, i], label=f'{model} model', linewidth=2)
            ax.set_title('Model Weights Over Time')
            ax.set_ylabel('Weight')
            ax.legend()
            ax.grid(True, alpha=0.3)
        else:
            ax.text(0.5, 0.5, 'No model weight data', ha='center', va='center', transform=ax.transAxes)

    def _plot_filter_stats(self, ax, time_steps):
        """필터 통계 플롯"""
        if hasattr(self.filter, 'effective_sample_sizes') and self.filter.effective_sample_sizes:
            ess_data = self.filter.effective_sample_sizes
            ax.plot(time_steps[:len(ess_data)], ess_data, 'g-', linewidth=2, label='ESS')
            ax.axhline(y=self.filter.n_particles * self.filter.resample_threshold,
                      color='red', linestyle='--', alpha=0.7, label='Resample Threshold')
            ax.set_title('Effective Sample Size')
            ax.set_ylabel('ESS')
            ax.legend()
            ax.grid(True, alpha=0.3)
        else:
            ax.text(0.5, 0.5, 'No filter statistics', ha='center', va='center', transform=ax.transAxes)

    def _plot_performance_metrics(self, ax):
        """성능 지표 막대 그래프"""
        if not self.performance_metrics:
            self.evaluate_performance()

        metrics = ['MAE', 'RMSE', 'Acc_10h', 'Acc_25h', 'Stability']
        values = [
            self.performance_metrics['mae'],
            self.performance_metrics['rmse'],
            self.performance_metrics['accuracy_10h'],
            self.performance_metrics['accuracy_25h'],
            self.performance_metrics['prediction_stability'] * 100
        ]

        colors = ['red', 'orange', 'green', 'blue', 'purple']
        bars = ax.bar(metrics, values, color=colors, alpha=0.7)

        # 값 표시
        for bar, value in zip(bars, values):
            height = bar.get_height()
            ax.text(bar.get_x() + bar.get_width()/2., height + height*0.01,
                   f'{value:.1f}', ha='center', va='bottom', fontsize=10)

        ax.set_title('Performance Metrics')
        ax.set_ylabel('Value')
        ax.grid(True, alpha=0.3, axis='y')
        plt.setp(ax.get_xticklabels(), rotation=45)

    def save_model(self, file_path: str) -> None:
        """
        모델 저장

        Args:
            file_path: 저장 파일 경로
        """
        model_data = {
            'turbine_id': self.turbine_id,
            'filter_type': self.filter_type,
            'filter_params': self.filter_params,
            'filter_state': self.filter.__dict__ if hasattr(self.filter, '__dict__') else None,
            'performance_metrics': self.performance_metrics,
            'timestamp': datetime.now().isoformat()
        }

        try:
            with open(file_path, 'wb') as f:
                pickle.dump(model_data, f)
            logger.info(f"모델 저장 완료: {file_path}")
        except Exception as e:
            logger.error(f"모델 저장 실패: {e}")
            raise

    def load_model(self, file_path: str) -> None:
        """
        모델 로딩

        Args:
            file_path: 모델 파일 경로
        """
        try:
            with open(file_path, 'rb') as f:
                model_data = pickle.load(f)

            self.turbine_id = model_data['turbine_id']
            self.filter_type = model_data['filter_type']
            self.filter_params = model_data['filter_params']
            self.performance_metrics = model_data.get('performance_metrics', {})

            # 필터 재초기화
            self.filter = self._initialize_filter()

            logger.info(f"모델 로딩 완료: {file_path}")
        except Exception as e:
            logger.error(f"모델 로딩 실패: {e}")
            raise

    def export_results(self, file_path: str, format: str = 'csv') -> None:
        """
        결과 내보내기

        Args:
            file_path: 저장 파일 경로
            format: 파일 형식 ('csv', 'excel', 'json')
        """
        if self.sensor_data is None or self.rul_predictions is None:
            raise ValueError("내보낼 결과가 없습니다.")

        # 결과 데이터 프레임 생성
        results_df = self.sensor_data.copy()
        results_df['health_index'] = self.health_indices
        results_df['predicted_rul'] = self.rul_predictions
        results_df['uncertainty'] = self.uncertainties

        if self.true_rul is not None:
            results_df['prediction_error'] = np.abs(self.rul_predictions - self.true_rul)

        try:
            if format == 'csv':
                results_df.to_csv(file_path, index=False)
            elif format == 'excel':
                with pd.ExcelWriter(file_path, engine='openpyxl') as writer:
                    results_df.to_excel(writer, sheet_name='Results', index=False)

                    # 성능 지표도 별도 시트에 저장
                    if self.performance_metrics:
                        perf_df = pd.DataFrame([self.performance_metrics])
                        perf_df.to_excel(writer, sheet_name='Performance', index=False)

            elif format == 'json':
                export_data = {
                    'results': results_df.to_dict('records'),
                    'performance_metrics': self.performance_metrics,
                    'metadata': {
                        'turbine_id': self.turbine_id,
                        'filter_type': self.filter_type,
                        'export_timestamp': datetime.now().isoformat()
                    }
                }
                with open(file_path, 'w') as f:
                    json.dump(export_data, f, indent=2, default=str)
            else:
                raise ValueError("지원되지 않는 파일 형식")

            logger.info(f"결과 내보내기 완료: {file_path}")
        except Exception as e:
            logger.error(f"결과 내보내기 실패: {e}")
            raise

    def generate_report(self) -> str:
        """
        예측 결과 리포트 생성

        Returns:
            리포트 문자열
        """
        if not self.performance_metrics:
            self.evaluate_performance()

        initial_rul_str = f"{self.true_rul[0]:.1f} hours" if self.true_rul is not None else "N/A"

        report = f"""
        ================================
        Wind Turbine RUL Prediction Report
        ================================

        Turbine ID: {self.turbine_id}
        Filter Type: {self.filter_type}
        Analysis Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

        Data Summary:
        - Total Data Points: {len(self.sensor_data) if self.sensor_data is not None else 'N/A'}
        - Data Length: {len(self.rul_predictions) if self.rul_predictions is not None else 'N/A'} time steps
        - Initial RUL: {initial_rul_str}
        - Final Predicted RUL: {self.rul_predictions[-1]:.1f} ± {self.uncertainties[-1]:.1f} hours
        
        Performance Metrics:
        - Mean Absolute Error (MAE): {self.performance_metrics.get('mae', 'N/A'):.2f} hours
        - Root Mean Square Error (RMSE): {self.performance_metrics.get('rmse', 'N/A'):.2f} hours
        - Mean Absolute Percentage Error (MAPE): {self.performance_metrics.get('mape', 'N/A'):.2f}%
        
        Accuracy:
        - Within 10 hours: {self.performance_metrics.get('accuracy_10h', 'N/A'):.1f}%
        - Within 25 hours: {self.performance_metrics.get('accuracy_25h', 'N/A'):.1f}%
        - Within 50 hours: {self.performance_metrics.get('accuracy_50h', 'N/A'):.1f}%
        
        Prediction Quality:
        - Prediction Stability: {self.performance_metrics.get('prediction_stability', 'N/A'):.3f}
        - Mean Uncertainty: {self.performance_metrics.get('mean_uncertainty', 'N/A'):.2f} hours
        - Uncertainty Correlation: {self.performance_metrics.get('uncertainty_correlation', 'N/A'):.3f}
        
        Critical Period Performance:
        - Critical MAE (RUL < 50h): {self.performance_metrics.get('critical_mae', 'N/A'):.2f} hours
        - Early Warning Accuracy: {self.performance_metrics.get('early_warning_accuracy', 'N/A'):.1f}%
        
        Filter Statistics:
        """

        # 필터별 추가 정보
        if hasattr(self.filter, 'get_filter_statistics'):
            filter_stats = self.filter.get_filter_statistics()
            report += f"""
        - Resampling Rate: {filter_stats.get('resampling_rate', 'N/A'):.2f}
        - Average ESS: {filter_stats.get('average_ess', 'N/A'):.1f}
        - Min/Max ESS: {filter_stats.get('min_ess', 'N/A'):.1f} / {filter_stats.get('max_ess', 'N/A'):.1f}
            """

        if isinstance(self.filter, AdaptiveParticleFilter):
            report += f"""
        - Final Particle Count: {self.filter.n_particles}
        - Adaptations Made: {len(self.filter.adaptation_history)}
            """

        if isinstance(self.filter, MultiModelParticleFilter):
            final_weights = dict(zip(self.filter.models, self.filter.model_weights))
            report += f"""
        - Model Weights: {final_weights}
            """

        report += f"""
        
        Recommendations:
        """

        # 권장사항 생성
        if self.performance_metrics.get('accuracy_25h', 0) > 80:
            report += "✓ High prediction accuracy achieved\n"
        else:
            report += "⚠ Consider tuning filter parameters for better accuracy\n"

        if self.performance_metrics.get('early_warning_accuracy', 0) > 70:
            report += "✓ Good early warning performance\n"
        else:
            report += "⚠ Early warning system needs improvement\n"

        if self.performance_metrics.get('prediction_stability', 0) > 0.8:
            report += "✓ Stable predictions\n"
        else:
            report += "⚠ Consider reducing process noise for more stable predictions\n"

        report += """
        ================================
        """

        return report

    def real_time_prediction(self,
                           new_sensor_data: Dict[str, float],
                           update_filter: bool = True) -> Tuple[float, float]:
        """
        실시간 RUL 예측 (새로운 센서 데이터 입력)

        Args:
            new_sensor_data: 새로운 센서 데이터 딕셔너리
            update_filter: 필터 업데이트 여부

        Returns:
            (예측 RUL, 불확실성)
        """
        # 건강 지수 계산
        temp_df = pd.DataFrame([new_sensor_data])
        health_index = self.data_loader.get_health_index(temp_df)[0]

        if update_filter and hasattr(self.filter, 'predict') and hasattr(self.filter, 'update'):
            # 단일 스텝 예측
            self.filter.predict()
            self.filter.update(health_index)
            self.filter.resample()

            # 현재 추정값 계산
            rul_est, rul_std = self.filter.estimate()

            logger.info(f"실시간 예측: RUL={rul_est:.1f}±{rul_std:.1f}, Health={health_index:.3f}")

            return rul_est, rul_std
        else:
            # 정적 예측 (필터 업데이트 없음)
            static_rul = DegradationConfig().max_rul * (1 - health_index)  # 간단한 선형 모델
            return static_rul, 0.0


def run_comparative_analysis(turbine_ids: List[int] = [1, 2, 3],
                           filter_types: List[str] = ['basic', 'adaptive', 'multi_model']) -> Dict:
    """
    여러 터빈과 필터 타입에 대한 비교 분석

    Args:
        turbine_ids: 분석할 터빈 ID 목록
        filter_types: 비교할 필터 타입 목록

    Returns:
        비교 분석 결과 딕셔너리
    """
    results = {}

    for turbine_id in turbine_ids:
        results[turbine_id] = {}

        for filter_type in filter_types:
            logger.info(f"분석 시작: Turbine {turbine_id}, Filter {filter_type}")

            # 예측기 초기화 및 실행
            predictor = RULPredictor(
                turbine_id=turbine_id,
                filter_type=filter_type,
                filter_params={'n_particles': 1000} if filter_type != 'multi_model'
                else {'n_particles_per_model': 500}
            )

            # 데이터 로딩 및 전처리
            predictor.load_data(data_length=200)
            predictor.preprocess_data()

            # 예측 및 평가
            predictor.predict_rul()
            performance = predictor.evaluate_performance()

            results[turbine_id][filter_type] = {
                'performance': performance,
                'predictor': predictor
            }

    return results


if __name__ == "__main__":
    # 기본 사용 예제
    print("=== RUL 예측기 테스트 ===")

    # 기본 예측기 테스트
    predictor = RULPredictor(
        turbine_id=1,
        filter_type='basic',
        filter_params={'n_particles': 1000, 'process_noise': 5.0}
    )

    # 데이터 로딩
    sensor_data = predictor.load_data(data_length=200)
    print(f"데이터 로딩 완료: {len(sensor_data)} samples")

    # 전처리
    predictor.preprocess_data()

    # RUL 예측
    rul_pred, uncertainties = predictor.predict_rul()
    print(f"예측 완료: 최종 RUL = {rul_pred[-1]:.1f} ± {uncertainties[-1]:.1f}")

    # 성능 평가
    performance = predictor.evaluate_performance()
    print(f"MAE: {performance['mae']:.2f}, 정확도(25h): {performance['accuracy_25h']:.1f}%")

    # 시각화
    predictor.visualize_results()

    # 리포트 생성
    report = predictor.generate_report()
    print(report)

    # 결과 내보내기
    # predictor.export_results('rul_results.csv', format='csv')

    # 실시간 예측 예제
    new_data = {
        'temperature': 75.0,
        'vibration': 1.2,
        'current': 105.0,
        'voltage': 395.0,
        'power_output': 1450.0
    }
    real_time_rul, real_time_std = predictor.real_time_prediction(new_data)
    print(f"실시간 예측: {real_time_rul:.1f} ± {real_time_std:.1f}")