"""
Performance Evaluation and Analysis Module
RUL 예측 성능 평가 및 분석 도구
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from typing import Dict, List, Tuple, Optional, Any
from scipy import stats
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
import logging

# 로깅 설정
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class PerformanceEvaluator:
    """
    RUL 예측 성능 평가 클래스
    """
    
    def __init__(self):
        """성능 평가기 초기화"""
        self.metrics_history = []
        self.comparative_results = {}
        
    def calculate_basic_metrics(self, 
                              true_values: np.ndarray, 
                              predicted_values: np.ndarray) -> Dict[str, float]:
        """
        기본 성능 지표 계산
        
        Args:
            true_values: 실제값
            predicted_values: 예측값
            
        Returns:
            성능 지표 딕셔너리
        """
        # 기본 오차 지표
        mae = mean_absolute_error(true_values, predicted_values)
        mse = mean_squared_error(true_values, predicted_values)
        rmse = np.sqrt(mse)
        
        # 상대 오차 지표 (RUL은 0에 도달할 수 있으므로 0인 샘플은 제외하고 계산)
        nonzero_mask = np.abs(true_values) > 1e-8
        if np.any(nonzero_mask):
            rel_err = np.abs(
                (true_values[nonzero_mask] - predicted_values[nonzero_mask])
                / true_values[nonzero_mask]
            )
            mape = np.mean(rel_err) * 100
            mdape = np.median(rel_err) * 100
        else:
            mape = float('nan')
            mdape = float('nan')

        # 대칭 절대 백분율 오차 (분모도 0 방어)
        denom = np.abs(predicted_values) + np.abs(true_values)
        smape_mask = denom > 1e-8
        if np.any(smape_mask):
            smape = np.mean(
                2 * np.abs(predicted_values[smape_mask] - true_values[smape_mask])
                / denom[smape_mask]
            ) * 100
        else:
            smape = float('nan')
        
        # 결정계수
        r2 = r2_score(true_values, predicted_values)
        
        # 상관계수
        correlation, p_value = stats.pearsonr(true_values, predicted_values)
        
        return {
            'mae': mae,
            'mse': mse,
            'rmse': rmse,
            'mape': mape,
            'mdape': mdape,
            'smape': smape,
            'r2_score': r2,
            'correlation': correlation,
            'correlation_pvalue': p_value
        }
    
    def calculate_accuracy_metrics(self, 
                                 true_values: np.ndarray, 
                                 predicted_values: np.ndarray,
                                 thresholds: List[float] = [5, 10, 25, 50]) -> Dict[str, float]:
        """
        정확도 지표 계산 (특정 오차 범위 내 예측 비율)
        
        Args:
            true_values: 실제값
            predicted_values: 예측값
            thresholds: 오차 임계값 목록
            
        Returns:
            정확도 지표 딕셔너리
        """
        abs_errors = np.abs(true_values - predicted_values)
        accuracy_metrics = {}
        
        for threshold in thresholds:
            accuracy = np.mean(abs_errors <= threshold) * 100
            accuracy_metrics[f'accuracy_{threshold}h'] = accuracy
        
        return accuracy_metrics
    
    def calculate_temporal_metrics(self, 
                                 true_values: np.ndarray, 
                                 predicted_values: np.ndarray) -> Dict[str, float]:
        """
        시간적 성능 지표 계산
        
        Args:
            true_values: 실제값
            predicted_values: 예측값
            
        Returns:
            시간적 성능 지표 딕셔너리
        """
        # 예측 안정성 (연속된 예측값의 변동성)
        pred_diff = np.diff(predicted_values)
        prediction_stability = 1.0 / (1.0 + np.std(pred_diff))
        
        # 추세 일치도
        true_trend = np.diff(true_values)
        pred_trend = np.diff(predicted_values)
        trend_correlation, _ = stats.pearsonr(true_trend, pred_trend)
        
        # 조기 경고 성능 (위험 구간에서의 성능)
        critical_threshold = np.percentile(true_values, 25)  # 하위 25%를 위험 구간으로 정의
        critical_mask = true_values <= critical_threshold
        
        if critical_mask.any():
            critical_mae = mean_absolute_error(
                true_values[critical_mask], predicted_values[critical_mask])
            critical_accuracy = np.mean(
                np.abs(true_values[critical_mask] - predicted_values[critical_mask]) <= 10) * 100
        else:
            critical_mae = float('inf')
            critical_accuracy = 0.0
        
        # 시간 지연 효과 (lag effect)
        max_lag = min(10, len(true_values) // 4)
        lag_correlations = []
        for lag in range(1, max_lag + 1):
            if lag < len(true_values):
                corr, _ = stats.pearsonr(true_values[:-lag], predicted_values[lag:])
                lag_correlations.append(corr)
        
        best_lag_correlation = max(lag_correlations) if lag_correlations else 0
        optimal_lag = np.argmax(lag_correlations) + 1 if lag_correlations else 0
        
        return {
            'prediction_stability': prediction_stability,
            'trend_correlation': trend_correlation,
            'critical_mae': critical_mae,
            'critical_accuracy': critical_accuracy,
            'best_lag_correlation': best_lag_correlation,
            'optimal_lag': optimal_lag
        }
    
    def calculate_uncertainty_metrics(self, 
                                    true_values: np.ndarray, 
                                    predicted_values: np.ndarray,
                                    uncertainties: np.ndarray) -> Dict[str, float]:
        """
        불확실성 관련 지표 계산
        
        Args:
            true_values: 실제값
            predicted_values: 예측값
            uncertainties: 예측 불확실성
            
        Returns:
            불확실성 지표 딕셔너리
        """
        abs_errors = np.abs(true_values - predicted_values)
        
        # 불확실성-오차 상관관계
        uncertainty_error_corr, _ = stats.pearsonr(uncertainties, abs_errors)
        
        # 평균 불확실성
        mean_uncertainty = np.mean(uncertainties)
        
        # 불확실성 대비 오차 비율
        uncertainty_efficiency = np.mean(abs_errors / (uncertainties + 1e-8))
        
        # 신뢰구간 적중률 (95% 신뢰구간)
        lower_bound = predicted_values - 1.96 * uncertainties
        upper_bound = predicted_values + 1.96 * uncertainties
        coverage_rate = np.mean((true_values >= lower_bound) & (true_values <= upper_bound)) * 100
        
        # 구간 너비 효율성
        interval_width = upper_bound - lower_bound
        normalized_interval_width = np.mean(interval_width / predicted_values) * 100
        
        # 불확실성 일관성 (낮은 불확실성 시점에서 높은 정확도 확인)
        low_uncertainty_mask = uncertainties <= np.percentile(uncertainties, 25)
        if low_uncertainty_mask.any():
            low_uncertainty_accuracy = np.mean(abs_errors[low_uncertainty_mask] <= 10) * 100
        else:
            low_uncertainty_accuracy = 0.0
        
        return {
            'uncertainty_error_correlation': uncertainty_error_corr,
            'mean_uncertainty': mean_uncertainty,
            'uncertainty_efficiency': uncertainty_efficiency,
            'coverage_rate_95': coverage_rate,
            'normalized_interval_width': normalized_interval_width,
            'low_uncertainty_accuracy': low_uncertainty_accuracy
        }
    
    def comprehensive_evaluation(self, 
                               true_values: np.ndarray, 
                               predicted_values: np.ndarray,
                               uncertainties: Optional[np.ndarray] = None) -> Dict[str, float]:
        """
        종합 성능 평가
        
        Args:
            true_values: 실제값
            predicted_values: 예측값
            uncertainties: 예측 불확실성 (옵션)
            
        Returns:
            전체 성능 지표 딕셔너리
        """
        # 기본 지표
        basic_metrics = self.calculate_basic_metrics(true_values, predicted_values)
        
        # 정확도 지표
        accuracy_metrics = self.calculate_accuracy_metrics(true_values, predicted_values)
        
        # 시간적 지표
        temporal_metrics = self.calculate_temporal_metrics(true_values, predicted_values)
        
        # 전체 지표 통합
        all_metrics = {**basic_metrics, **accuracy_metrics, **temporal_metrics}
        
        # 불확실성 지표 (제공된 경우)
        if uncertainties is not None:
            uncertainty_metrics = self.calculate_uncertainty_metrics(
                true_values, predicted_values, uncertainties)
            all_metrics.update(uncertainty_metrics)
        
        # 종합 점수 계산
        overall_score = self._calculate_overall_score(all_metrics)
        all_metrics['overall_score'] = overall_score
        
        return all_metrics
    
    def _calculate_overall_score(self, metrics: Dict[str, float]) -> float:
        """
        종합 성능 점수 계산 (0-100 점수)
        
        Args:
            metrics: 성능 지표 딕셔너리
            
        Returns:
            종합 점수
        """
        # 가중치 정의
        weights = {
            'mae': -0.2,  # 낮을수록 좋음
            'rmse': -0.15,
            'accuracy_25h': 0.15,  # 높을수록 좋음
            'r2_score': 0.1,
            'prediction_stability': 0.1,
            'correlation': 0.1
        }
        
        # 정규화된 점수 계산
        normalized_score = 0
        total_weight = 0
        
        for metric, weight in weights.items():
            if metric in metrics:
                value = metrics[metric]
                
                if weight < 0:  # 낮을수록 좋은 지표
                    # MAE, RMSE를 0-100 점수로 변환 (100 - normalized_error)
                    if metric == 'mae':
                        normalized_value = max(0, 100 - value)  # MAE가 0일 때 100점
                    elif metric == 'rmse':
                        normalized_value = max(0, 100 - value)
                    else:
                        normalized_value = max(0, 100 - value * 10)
                else:  # 높을수록 좋은 지표
                    if metric in ['accuracy_25h', 'correlation', 'r2_score']:
                        if metric == 'accuracy_25h':
                            normalized_value = value  # 이미 0-100 범위
                        else:
                            normalized_value = value * 100  # 0-1을 0-100으로 변환
                    else:
                        normalized_value = min(100, value * 100)
                
                normalized_score += abs(weight) * normalized_value
                total_weight += abs(weight)
        
        return normalized_score / total_weight if total_weight > 0 else 0
    
    def compare_models(self, 
                      results: Dict[str, Dict[str, Any]],
                      model_names: Optional[List[str]] = None) -> pd.DataFrame:
        """
        여러 모델 성능 비교
        
        Args:
            results: 모델별 결과 딕셔너리
            model_names: 모델 이름 목록
            
        Returns:
            비교 결과 DataFrame
        """
        if model_names is None:
            model_names = list(results.keys())
        
        comparison_data = []
        
        for model_name in model_names:
            if model_name in results:
                metrics = results[model_name]
                metrics['model'] = model_name
                comparison_data.append(metrics)
        
        comparison_df = pd.DataFrame(comparison_data)
        
        # 주요 지표별 순위 계산
        ranking_metrics = ['mae', 'rmse', 'accuracy_25h', 'r2_score', 'overall_score']
        for metric in ranking_metrics:
            if metric in comparison_df.columns:
                ascending = metric in ['mae', 'rmse']  # 낮을수록 좋은 지표
                comparison_df[f'{metric}_rank'] = comparison_df[metric].rank(ascending=ascending)
        
        return comparison_df.set_index('model')
    
    def visualize_performance(self, 
                            true_values: np.ndarray,
                            predicted_values: np.ndarray,
                            uncertainties: Optional[np.ndarray] = None,
                            title: str = "Performance Analysis",
                            save_path: Optional[str] = None):
        """
        성능 시각화
        
        Args:
            true_values: 실제값
            predicted_values: 예측값
            uncertainties: 불확실성
            title: 그래프 제목
            save_path: 저장 경로
        """
        fig, axes = plt.subplots(2, 3, figsize=(18, 12))
        fig.suptitle(title, fontsize=16)
        
        # 1. 실제값 vs 예측값 산점도
        axes[0, 0].scatter(true_values, predicted_values, alpha=0.6, s=30)
        min_val = min(true_values.min(), predicted_values.min())
        max_val = max(true_values.max(), predicted_values.max())
        axes[0, 0].plot([min_val, max_val], [min_val, max_val], 'r--', linewidth=2)
        axes[0, 0].set_xlabel('True Values')
        axes[0, 0].set_ylabel('Predicted Values')
        axes[0, 0].set_title('True vs Predicted')
        axes[0, 0].grid(True, alpha=0.3)
        
        # R² 값 표시
        r2 = r2_score(true_values, predicted_values)
        axes[0, 0].text(0.05, 0.95, f'R² = {r2:.3f}', transform=axes[0, 0].transAxes,
                       bbox=dict(boxstyle='round', facecolor='white', alpha=0.8))
        
        # 2. 잔차 플롯
        residuals = predicted_values - true_values
        axes[0, 1].scatter(predicted_values, residuals, alpha=0.6, s=30)
        axes[0, 1].axhline(y=0, color='r', linestyle='--')
        axes[0, 1].set_xlabel('Predicted Values')
        axes[0, 1].set_ylabel('Residuals')
        axes[0, 1].set_title('Residual Plot')
        axes[0, 1].grid(True, alpha=0.3)
        
        # 3. 오차 히스토그램
        abs_errors = np.abs(residuals)
        axes[0, 2].hist(abs_errors, bins=30, alpha=0.7, edgecolor='black')
        axes[0, 2].axvline(x=np.mean(abs_errors), color='r', linestyle='--', 
                          label=f'Mean = {np.mean(abs_errors):.2f}')
        axes[0, 2].set_xlabel('Absolute Error')
        axes[0, 2].set_ylabel('Frequency')
        axes[0, 2].set_title('Error Distribution')
        axes[0, 2].legend()
        axes[0, 2].grid(True, alpha=0.3)
        
        # 4. 시계열 비교
        time_steps = np.arange(len(true_values))
        axes[1, 0].plot(time_steps, true_values, 'g-', linewidth=2, label='True', alpha=0.8)
        axes[1, 0].plot(time_steps, predicted_values, 'b--', linewidth=2, label='Predicted', alpha=0.8)
        
        if uncertainties is not None:
            axes[1, 0].fill_between(time_steps,
                                   predicted_values - 2*uncertainties,
                                   predicted_values + 2*uncertainties,
                                   alpha=0.3, color='blue', label='95% CI')
        
        axes[1, 0].set_xlabel('Time Steps')
        axes[1, 0].set_ylabel('RUL (hours)')
        axes[1, 0].set_title('Time Series Comparison')
        axes[1, 0].legend()
        axes[1, 0].grid(True, alpha=0.3)
        
        # 5. 누적 오차
        cumulative_error = np.cumsum(abs_errors)
        axes[1, 1].plot(time_steps, cumulative_error, 'purple', linewidth=2)
        axes[1, 1].set_xlabel('Time Steps')
        axes[1, 1].set_ylabel('Cumulative Absolute Error')
        axes[1, 1].set_title('Cumulative Error')
        axes[1, 1].grid(True, alpha=0.3)
        
        # 6. 불확실성 분석 (제공된 경우)
        if uncertainties is not None:
            axes[1, 2].scatter(uncertainties, abs_errors, alpha=0.6, s=30)
            corr_coef, _ = stats.pearsonr(uncertainties, abs_errors)
            axes[1, 2].set_xlabel('Uncertainty')
            axes[1, 2].set_ylabel('Absolute Error')
            axes[1, 2].set_title(f'Uncertainty vs Error (r={corr_coef:.3f})')
            axes[1, 2].grid(True, alpha=0.3)
        else:
            # 정확도 누적 분포
            error_thresholds = np.arange(0, 101, 5)
            accuracies = [np.mean(abs_errors <= th) * 100 for th in error_thresholds]
            axes[1, 2].plot(error_thresholds, accuracies, 'orange', linewidth=2, marker='o')
            axes[1, 2].set_xlabel('Error Threshold (hours)')
            axes[1, 2].set_ylabel('Accuracy (%)')
            axes[1, 2].set_title('Accuracy vs Error Threshold')
            axes[1, 2].grid(True, alpha=0.3)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            logger.info(f"성능 분석 그래프 저장: {save_path}")
        
        plt.show()
    
    def generate_performance_report(self, 
                                  metrics: Dict[str, float],
                                  model_name: str = "Model") -> str:
        """
        성능 리포트 생성
        
        Args:
            metrics: 성능 지표 딕셔너리
            model_name: 모델 이름
            
        Returns:
            성능 리포트 문자열
        """
        report = f"""
        ================================
        Performance Evaluation Report
        ================================
        
        Model: {model_name}
        Evaluation Date: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}
        
        === Basic Performance Metrics ===
        Mean Absolute Error (MAE): {metrics.get('mae', 'N/A'):.2f} hours
        Root Mean Square Error (RMSE): {metrics.get('rmse', 'N/A'):.2f} hours
        Mean Absolute Percentage Error (MAPE): {metrics.get('mape', 'N/A'):.2f}%
        Symmetric MAPE: {metrics.get('smape', 'N/A'):.2f}%
        R² Score: {metrics.get('r2_score', 'N/A'):.3f}
        Correlation: {metrics.get('correlation', 'N/A'):.3f}
        
        === Accuracy Metrics ===
        Within 5 hours: {metrics.get('accuracy_5h', 'N/A'):.1f}%
        Within 10 hours: {metrics.get('accuracy_10h', 'N/A'):.1f}%
        Within 25 hours: {metrics.get('accuracy_25h', 'N/A'):.1f}%
        Within 50 hours: {metrics.get('accuracy_50h', 'N/A'):.1f}%
        
        === Temporal Performance ===
        Prediction Stability: {metrics.get('prediction_stability', 'N/A'):.3f}
        Trend Correlation: {metrics.get('trend_correlation', 'N/A'):.3f}
        Critical Period MAE: {metrics.get('critical_mae', 'N/A'):.2f} hours
        Critical Period Accuracy: {metrics.get('critical_accuracy', 'N/A'):.1f}%
        
        === Uncertainty Analysis ===
        """
        
        if 'mean_uncertainty' in metrics:
            report += f"""
        Mean Uncertainty: {metrics.get('mean_uncertainty', 'N/A'):.2f} hours
        Uncertainty-Error Correlation: {metrics.get('uncertainty_error_correlation', 'N/A'):.3f}
        95% Coverage Rate: {metrics.get('coverage_rate_95', 'N/A'):.1f}%
        Uncertainty Efficiency: {metrics.get('uncertainty_efficiency', 'N/A'):.2f}
            """
        else:
            report += "\n        No uncertainty data available"
        
        # 종합 평가
        overall_score = metrics.get('overall_score', 0)
        if overall_score >= 80:
            performance_grade = "Excellent (A)"
        elif overall_score >= 70:
            performance_grade = "Good (B)"
        elif overall_score >= 60:
            performance_grade = "Fair (C)"
        else:
            performance_grade = "Poor (D)"
        
        report += f"""
        
        === Overall Assessment ===
        Overall Score: {overall_score:.1f}/100
        Performance Grade: {performance_grade}
        
        === Recommendations ===
        """
        
        # 개선 권장사항
        if metrics.get('mae', 100) > 25:
            report += "• Consider improving model accuracy (high MAE)\n"
        
        if metrics.get('accuracy_25h', 0) < 70:
            report += "• Focus on improving 25-hour accuracy threshold\n"
        
        if metrics.get('prediction_stability', 0) < 0.7:
            report += "• Reduce prediction volatility for more stable forecasts\n"
        
        if metrics.get('critical_accuracy', 0) < 60:
            report += "• Improve early warning performance for critical periods\n"
        
        if 'uncertainty_error_correlation' in metrics and metrics['uncertainty_error_correlation'] < 0.5:
            report += "• Improve uncertainty quantification reliability\n"
        
        if metrics.get('r2_score', 0) < 0.8:
            report += "• Enhance model's explanatory power\n"
        
        report += """
        ================================
        """
        
        return report


class ComparativeAnalyzer:
    """
    모델 비교 분석 클래스
    """
    
    def __init__(self):
        """비교 분석기 초기화"""
        self.evaluator = PerformanceEvaluator()
        
    def run_comparative_study(self, 
                            models_data: Dict[str, Tuple[np.ndarray, np.ndarray, Optional[np.ndarray]]],
                            save_results: bool = True) -> Dict[str, Any]:
        """
        모델 비교 연구 실행
        
        Args:
            models_data: {model_name: (true_values, predictions, uncertainties)} 형태의 딕셔너리
            save_results: 결과 저장 여부
            
        Returns:
            비교 분석 결과
        """
        all_results = {}
        performance_summary = {}
        
        # 각 모델 평가
        for model_name, (true_vals, pred_vals, uncertainties) in models_data.items():
            logger.info(f"모델 평가 중: {model_name}")
            
            try:
                metrics = self.evaluator.comprehensive_evaluation(
                    true_vals, pred_vals, uncertainties)

                all_results[model_name] = metrics
                performance_summary[model_name] = {
                    'MAE': metrics['mae'],
                    'RMSE': metrics['rmse'],
                    'Accuracy_25h': metrics['accuracy_25h'],
                    'Overall_Score': metrics.get('overall_score', 0)
                }
            except Exception as e:
                logger.error(f"모델 {model_name} 평가 중 오류: {e}")
                continue

        if not all_results:
            logger.error("평가된 모델이 없습니다.")
            return {}

        # 비교 분석
        try:
            comparison_df = self.evaluator.compare_models(all_results)
        except Exception as e:
            logger.error(f"모델 비교 중 오류: {e}")
            comparison_df = pd.DataFrame(all_results).T

        # 통계적 유의성 검정
        try:
            statistical_tests = self._perform_statistical_tests(models_data)
        except Exception as e:
            logger.error(f"통계 검정 중 오류: {e}")
            statistical_tests = {}

        # 시각화
        try:
            self._visualize_comparison(models_data, performance_summary)
        except Exception as e:
            logger.warning(f"시각화 중 오류: {e}")

        results = {
            'detailed_metrics': all_results,
            'comparison_table': comparison_df,
            'statistical_tests': statistical_tests,
            'summary': performance_summary
        }

        if save_results:
            try:
                self._save_comparison_results(results)
            except Exception as e:
                logger.warning(f"결과 저장 중 오류: {e}")

        return results

    def _perform_statistical_tests(self,
                                 models_data: Dict[str, Tuple]) -> Dict[str, Any]:
        """통계적 유의성 검정"""
        model_names = list(models_data.keys())
        test_results = {}

        if len(model_names) < 2:
            return test_results

        # 각 모델 쌍에 대해 검정 수행
        for i in range(len(model_names)):
            for j in range(i + 1, len(model_names)):
                model1, model2 = model_names[i], model_names[j]

                true_vals1, pred_vals1, _ = models_data[model1]
                true_vals2, pred_vals2, _ = models_data[model2]

                # 동일한 데이터에 대한 예측이라고 가정
                errors1 = np.abs(true_vals1 - pred_vals1)
                errors2 = np.abs(true_vals2 - pred_vals2)

                # Wilcoxon signed-rank test (대응표본)
                statistic, p_value = stats.wilcoxon(errors1, errors2, alternative='two-sided')

                test_results[f"{model1}_vs_{model2}"] = {
                    'statistic': statistic,
                    'p_value': p_value,
                    'significant': p_value < 0.05,
                    'better_model': model1 if np.mean(errors1) < np.mean(errors2) else model2
                }

        return test_results

    def _visualize_comparison(self,
                            models_data: Dict[str, Tuple],
                            performance_summary: Dict[str, Dict]) -> None:
        """비교 시각화"""
        n_models = len(models_data)

        # 성능 지표 비교 차트
        fig, axes = plt.subplots(2, 2, figsize=(15, 12))
        fig.suptitle('Model Performance Comparison', fontsize=16)

        models = list(performance_summary.keys())

        # MAE 비교
        mae_values = [performance_summary[model]['MAE'] for model in models]
        axes[0, 0].bar(models, mae_values, color='skyblue', alpha=0.7)
        axes[0, 0].set_title('Mean Absolute Error')
        axes[0, 0].set_ylabel('MAE (hours)')
        axes[0, 0].tick_params(axis='x', rotation=45)

        # RMSE 비교
        rmse_values = [performance_summary[model]['RMSE'] for model in models]
        axes[0, 1].bar(models, rmse_values, color='lightcoral', alpha=0.7)
        axes[0, 1].set_title('Root Mean Square Error')
        axes[0, 1].set_ylabel('RMSE (hours)')
        axes[0, 1].tick_params(axis='x', rotation=45)

        # 정확도 비교
        acc_values = [performance_summary[model]['Accuracy_25h'] for model in models]
        axes[1, 0].bar(models, acc_values, color='lightgreen', alpha=0.7)
        axes[1, 0].set_title('Accuracy (within 25h)')
        axes[1, 0].set_ylabel('Accuracy (%)')
        axes[1, 0].tick_params(axis='x', rotation=45)

        # 종합 점수 비교
        score_values = [performance_summary[model]['Overall_Score'] for model in models]
        bars = axes[1, 1].bar(models, score_values, color='gold', alpha=0.7)
        axes[1, 1].set_title('Overall Performance Score')
        axes[1, 1].set_ylabel('Score (0-100)')
        axes[1, 1].tick_params(axis='x', rotation=45)

        # 최고 성능 모델 강조
        best_idx = np.argmax(score_values)
        bars[best_idx].set_color('orange')

        plt.tight_layout()
        plt.show()

        # 예측 결과 비교 (시계열)
        plt.figure(figsize=(15, 8))
        colors = ['blue', 'red', 'green', 'purple', 'orange']

        for i, (model_name, (true_vals, pred_vals, _)) in enumerate(models_data.items()):
            if i == 0:  # 첫 번째 모델에서만 실제값 표시
                plt.plot(true_vals, 'black', linewidth=2, label='True Values', alpha=0.8)

            color = colors[i % len(colors)]
            plt.plot(pred_vals, color=color, linewidth=1.5, linestyle='--',
                    label=f'{model_name} Prediction', alpha=0.7)

        plt.xlabel('Time Steps')
        plt.ylabel('RUL (hours)')
        plt.title('Model Predictions Comparison')
        plt.legend()
        plt.grid(True, alpha=0.3)
        plt.show()

    def _save_comparison_results(self, results: Dict[str, Any]) -> None:
        """비교 결과 저장"""
        timestamp = pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')

        # 상세 지표를 CSV로 저장
        comparison_df = results['comparison_table']
        comparison_df.to_csv(f'model_comparison_{timestamp}.csv')

        # 요약 정보를 JSON으로 저장
        import json
        with open(f'comparison_summary_{timestamp}.json', 'w') as f:
            # NumPy 배열을 리스트로 변환
            summary_serializable = {}
            for key, value in results['summary'].items():
                summary_serializable[key] = {k: float(v) for k, v in value.items()}

            json.dump({
                'summary': summary_serializable,
                'statistical_tests': results['statistical_tests']
            }, f, indent=2)

        logger.info(f"비교 결과 저장 완료: {timestamp}")


if __name__ == "__main__":
    # 테스트 코드
    print("=== 성능 평가 모듈 테스트 ===")

    # 가상 데이터 생성
    np.random.seed(42)
    n_samples = 200
    true_values = 500 - np.linspace(0, 400, n_samples) + np.random.normal(0, 10, n_samples)

    # 여러 모델의 예측 결과 시뮬레이션
    model1_pred = true_values + np.random.normal(0, 15, n_samples)  # 기본 모델
    model2_pred = true_values + np.random.normal(0, 10, n_samples)  # 개선된 모델
    model3_pred = true_values + np.random.normal(0, 20, n_samples) + 5  # 편향된 모델

    uncertainties1 = np.abs(np.random.normal(10, 5, n_samples))
    uncertainties2 = np.abs(np.random.normal(8, 3, n_samples))
    uncertainties3 = np.abs(np.random.normal(15, 7, n_samples))

    # 성능 평가기 테스트
    evaluator = PerformanceEvaluator()

    print("\n1. 기본 성능 평가")
    metrics1 = evaluator.comprehensive_evaluation(true_values, model1_pred, uncertainties1)
    print(f"Model 1 - MAE: {metrics1['mae']:.2f}, Overall Score: {metrics1['overall_score']:.1f}")

    # 성능 시각화
    evaluator.visualize_performance(true_values, model1_pred, uncertainties1, "Model 1 Performance")

    print("\n2. 모델 비교 분석")
    # 비교 분석기 테스트
    analyzer = ComparativeAnalyzer()

    models_data = {
        'Basic_PF': (true_values, model1_pred, uncertainties1),
        'Improved_PF': (true_values, model2_pred, uncertainties2),
        'Biased_PF': (true_values, model3_pred, uncertainties3)
    }

    comparison_results = analyzer.run_comparative_study(models_data, save_results=False)

    print("\n성능 순위:")
    comparison_df = comparison_results['comparison_table']
    print(comparison_df[['mae', 'accuracy_25h', 'overall_score']].round(2))

    print("\n통계적 유의성 검정:")
    for test_name, test_result in comparison_results['statistical_tests'].items():
        significance = "유의함" if test_result['significant'] else "유의하지 않음"
        print(f"{test_name}: p={test_result['p_value']:.4f} ({significance})")

    # 성능 리포트 생성
    print("\n3. 성능 리포트")
    report = evaluator.generate_performance_report(metrics1, "Basic Particle Filter")
    print(report)