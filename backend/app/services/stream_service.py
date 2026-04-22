"""
NDJSON streaming service.

backend/run_filter 가 스텝 콜백을 동기적으로 호출하므로, 이를 스레드풀에서 실행하면서
`asyncio.Queue` 로 이벤트를 async generator 에 전달한다.

이벤트 스키마 (line-delimited JSON):
  {"type":"start", "total": N, "config": {...}}
  {"type":"step",  "step": i, "total": N, "rul": r, "std": s, "ess": e,
                   "resampled": bool, "health_index": h}
  {"type":"done",  "result": <ExperimentResult>}
  {"type":"error", "message": "..."}
"""

from __future__ import annotations

import asyncio
import logging
import threading
import uuid
from datetime import datetime, timezone
from typing import AsyncIterator, Optional

import numpy as np
import orjson

from app.api.schemas import (
    ExperimentRequest,
    ExperimentResult,
    FilterStats,
    SensorSeries,
)
from app.core.json_utils import sanitize_json
from app.services.predictor_service import _extract_filter_stats, _to_list
from rul_predictor import RULPredictor
from utils import set_global_seed

logger = logging.getLogger(__name__)


_DONE = object()


def _encode(event: dict) -> bytes:
    """orjson 으로 NaN/Inf 자동 처리 후 줄바꿈 구분."""
    clean = sanitize_json(event)
    return orjson.dumps(clean) + b"\n"


async def stream_experiment(
    req: ExperimentRequest,
    cancel_event: Optional[threading.Event] = None,
) -> AsyncIterator[bytes]:
    """
    실험을 실행하면서 step 이벤트를 NDJSON 으로 스트림한다.

    caller 쪽에서 연결이 끊기면 `cancel_event` 를 set 해주어야 한다.
    (FastAPI StreamingResponse 는 연결이 끊겨도 generator 를 바로 GC 하지 않을 수 있음.)
    """
    if req.filter_params.filter_type == "multi_model":
        yield _encode({
            "type": "error",
            "message": "multi_model filter 는 streaming 을 지원하지 않습니다. "
                       "/api/experiments 동기 엔드포인트를 사용하세요.",
        })
        return

    loop = asyncio.get_running_loop()
    queue: asyncio.Queue = asyncio.Queue()
    cancel_event = cancel_event or threading.Event()

    def on_step(_i: int, payload: dict) -> None:
        loop.call_soon_threadsafe(
            queue.put_nowait, {"type": "step", **payload}
        )

    def worker() -> None:
        try:
            if req.seed is not None:
                set_global_seed(req.seed)

            fp = req.filter_params
            filter_type = fp.filter_type
            filter_params = fp.model_dump(exclude={"filter_type"})

            predictor = RULPredictor(
                turbine_id=req.turbine_id,
                filter_type=filter_type,
                filter_params=filter_params,
            )
            predictor.load_data(
                data_source="simulation", data_length=req.data_length
            )
            if req.preprocess.enabled:
                predictor.preprocess_data(
                    smoothing_window=req.preprocess.smoothing_window,
                    outlier_threshold=req.preprocess.outlier_threshold,
                )

            predictor.predict_rul(
                initial_rul_range=tuple(req.initial_rul_range),
                degradation_model=req.degradation_model,
                observation_model=req.observation_model,
                on_step=on_step,
                cancel_event=cancel_event,
            )

            sensor_df = predictor.sensor_data

            # 취소되었을 수 있으므로 반환된 예측 길이에 맞춰 true_rul 을 자른 뒤 평가한다.
            n = len(predictor.rul_predictions)
            if predictor.true_rul is not None and len(predictor.true_rul) != n:
                predictor.true_rul = np.asarray(predictor.true_rul)[:n]

            try:
                metrics = sanitize_json(predictor.evaluate_performance())
            except Exception:
                logger.exception("evaluate_performance failed; returning empty metrics")
                metrics = {}

            result = ExperimentResult(
                experiment_id=uuid.uuid4().hex,
                created_at=datetime.now(timezone.utc).isoformat(),
                config=req,
                timestamps=_to_list(sensor_df["timestamp"].iloc[:n]),
                sensor=SensorSeries(
                    temperature=_to_list(sensor_df["temperature"].iloc[:n]),
                    vibration=_to_list(sensor_df["vibration"].iloc[:n]),
                    current=_to_list(sensor_df["current"].iloc[:n]),
                    voltage=_to_list(sensor_df["voltage"].iloc[:n]),
                    power_output=_to_list(sensor_df["power_output"].iloc[:n]),
                ),
                health_index=_to_list(np.asarray(predictor.health_indices)[:n]),
                rul_true=_to_list(predictor.true_rul[:n]) if predictor.true_rul is not None else None,
                rul_pred=_to_list(predictor.rul_predictions),
                uncertainty=_to_list(predictor.uncertainties),
                metrics=metrics,
                filter_stats=_extract_filter_stats(predictor),
            )

            loop.call_soon_threadsafe(
                queue.put_nowait,
                {"type": "done", "cancelled": cancel_event.is_set(),
                 "result": result.model_dump()},
            )
        except Exception as e:  # noqa: BLE001
            logger.exception("streaming worker failed")
            loop.call_soon_threadsafe(
                queue.put_nowait, {"type": "error", "message": str(e)}
            )
        finally:
            loop.call_soon_threadsafe(queue.put_nowait, _DONE)

    # Start header event
    yield _encode({
        "type": "start",
        "total": req.data_length,
        "filter_type": req.filter_params.filter_type,
    })

    # 워커 스레드 띄우기
    loop.run_in_executor(None, worker)

    while True:
        event = await queue.get()
        if event is _DONE:
            break
        yield _encode(event)
