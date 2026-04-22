"""
RULPredictor 를 HTTP 계층에서 사용할 수 있는 형태로 래핑.

핵심 설계:
  * 요청마다 새 RULPredictor 인스턴스 — 스레드 간 상태 공유 없음.
  * ndarray → list 변환을 서비스 경계에서 일괄 처리.
  * NaN / Inf 지표를 None 으로 치환.
  * CPU 바운드이므로 라우트에서 `run_in_threadpool` 을 통해 호출해야 한다.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any

import numpy as np

from app.api.schemas import (
    ExperimentRequest,
    ExperimentResult,
    FilterStats,
    SensorSeries,
)
from app.core.json_utils import sanitize_json
from rul_predictor import RULPredictor
from utils import set_global_seed

logger = logging.getLogger(__name__)


def _to_list(arr) -> list[float]:
    if arr is None:
        return []
    return np.asarray(arr).astype(float).tolist()


def _extract_filter_stats(predictor: RULPredictor) -> FilterStats:
    filter_obj = predictor.filter
    if hasattr(filter_obj, "get_filter_statistics"):
        stats: dict[str, Any] = filter_obj.get_filter_statistics() or {}
    else:
        stats = {}
    clean = sanitize_json(stats)
    # FilterStats 는 추가 필드를 허용하지 않으므로 모르는 키는 버린다.
    allowed = set(FilterStats.model_fields.keys())
    return FilterStats(**{k: v for k, v in clean.items() if k in allowed})


def run_experiment(req: ExperimentRequest) -> ExperimentResult:
    """단일 실험 실행. CPU 바운드이므로 스레드풀에서 호출할 것."""
    if req.seed is not None:
        set_global_seed(req.seed)

    fp = req.filter_params
    filter_type = fp.filter_type
    filter_params = fp.model_dump(exclude={"filter_type"})

    logger.info(
        "Running experiment turbine=%s filter=%s length=%s",
        req.turbine_id, filter_type, req.data_length,
    )

    predictor = RULPredictor(
        turbine_id=req.turbine_id,
        filter_type=filter_type,
        filter_params=filter_params,
    )
    predictor.load_data(data_source="simulation", data_length=req.data_length)

    if req.preprocess.enabled:
        predictor.preprocess_data(
            smoothing_window=req.preprocess.smoothing_window,
            outlier_threshold=req.preprocess.outlier_threshold,
        )

    predictor.predict_rul(
        initial_rul_range=tuple(req.initial_rul_range),
        degradation_model=req.degradation_model,
        observation_model=req.observation_model,
    )

    metrics = sanitize_json(predictor.evaluate_performance())

    sensor_df = predictor.sensor_data
    return ExperimentResult(
        experiment_id=uuid.uuid4().hex,
        created_at=datetime.now(timezone.utc).isoformat(),
        config=req,
        timestamps=_to_list(sensor_df["timestamp"]),
        sensor=SensorSeries(
            temperature=_to_list(sensor_df["temperature"]),
            vibration=_to_list(sensor_df["vibration"]),
            current=_to_list(sensor_df["current"]),
            voltage=_to_list(sensor_df["voltage"]),
            power_output=_to_list(sensor_df["power_output"]),
        ),
        health_index=_to_list(predictor.health_indices),
        rul_true=_to_list(predictor.true_rul) if predictor.true_rul is not None else None,
        rul_pred=_to_list(predictor.rul_predictions),
        uncertainty=_to_list(predictor.uncertainties),
        metrics=metrics,
        filter_stats=_extract_filter_stats(predictor),
    )
