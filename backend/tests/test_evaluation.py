import numpy as np

from evaluation import PerformanceEvaluator


def test_mape_handles_zero_true_values():
    evaluator = PerformanceEvaluator()
    true_vals = np.array([0.0, 0.0, 10.0, 20.0])
    pred_vals = np.array([1.0, 0.5, 12.0, 18.0])
    metrics = evaluator.calculate_basic_metrics(true_vals, pred_vals)
    # 0인 샘플은 제외되고 계산되므로 NaN/Inf가 없어야 함
    assert np.isfinite(metrics["mape"])
    assert np.isfinite(metrics["mdape"])
    assert np.isfinite(metrics["smape"])


def test_mape_all_zero_returns_nan():
    evaluator = PerformanceEvaluator()
    true_vals = np.zeros(5)
    pred_vals = np.zeros(5)
    metrics = evaluator.calculate_basic_metrics(true_vals, pred_vals)
    assert np.isnan(metrics["mape"])
    assert np.isnan(metrics["mdape"])
    assert np.isnan(metrics["smape"])


def test_basic_metrics_perfect_prediction():
    evaluator = PerformanceEvaluator()
    true_vals = np.linspace(10, 100, 20)
    pred_vals = true_vals.copy()
    metrics = evaluator.calculate_basic_metrics(true_vals, pred_vals)
    assert metrics["mae"] == 0
    assert metrics["rmse"] == 0
    assert metrics["r2_score"] == 1.0
