"""
REST endpoints.
"""

from __future__ import annotations

import logging
import threading

import orjson
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse

from app.api.schemas import (
    AdaptiveFilterParams,
    BasicFilterParams,
    ExperimentRequest,
    ExperimentResult,
    ExperimentSummary,
    FilterCatalogEntry,
    MetaResponse,
    MultiModelFilterParams,
)
from app.repositories import experiments as repo
from app.services.predictor_service import run_experiment
from app.services.stream_service import stream_experiment

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["experiments"])


@router.get("/meta/filters", response_model=MetaResponse, tags=["meta"])
def get_meta() -> MetaResponse:
    """필터 타입과 각 타입의 기본값을 반환. 프런트 폼 렌더링용."""
    return MetaResponse(
        filters=[
            FilterCatalogEntry(
                filter_type="basic",
                display_name="Basic Particle Filter",
                defaults=BasicFilterParams().model_dump(),
            ),
            FilterCatalogEntry(
                filter_type="adaptive",
                display_name="Adaptive Particle Filter",
                defaults=AdaptiveFilterParams().model_dump(),
            ),
            FilterCatalogEntry(
                filter_type="multi_model",
                display_name="Multi-Model Particle Filter",
                defaults=MultiModelFilterParams().model_dump(),
            ),
        ],
        degradation_models=["linear", "exponential", "weibull"],
        observation_models=["linear", "exponential"],
    )


def _persist(result: ExperimentResult) -> None:
    try:
        repo.save(result)
    except Exception:
        logger.exception("failed to persist experiment %s", result.experiment_id)


@router.post("/experiments", response_model=ExperimentResult)
async def create_experiment(req: ExperimentRequest) -> ExperimentResult:
    """단일 실험을 동기 실행하고 전체 결과를 반환. 완료된 결과는 DB에 영속화."""
    result = await run_in_threadpool(run_experiment, req)
    await run_in_threadpool(_persist, result)
    return result


@router.post("/experiments/stream")
async def create_experiment_stream(req: ExperimentRequest, request: Request) -> StreamingResponse:
    """
    NDJSON 스트리밍 엔드포인트. basic/adaptive 만 지원.
    'done' 이벤트를 인터셉트해 DB에도 저장한다.
    """
    cancel_event = threading.Event()

    async def body_iter():
        try:
            async for chunk in stream_experiment(req, cancel_event=cancel_event):
                if await request.is_disconnected():
                    logger.info("client disconnected; cancelling filter run")
                    cancel_event.set()
                    break
                # 'done' 이벤트에 포함된 result 를 파싱해 persist.
                try:
                    event = orjson.loads(chunk)
                    if event.get("type") == "done" and "result" in event:
                        result_obj = ExperimentResult.model_validate(event["result"])
                        await run_in_threadpool(_persist, result_obj)
                except Exception:
                    logger.exception("stream persist hook failed")
                yield chunk
        finally:
            cancel_event.set()

    return StreamingResponse(
        body_iter(),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@router.get("/experiments", response_model=list[ExperimentSummary])
def list_experiments(limit: int = 200) -> list[ExperimentSummary]:
    """저장된 실험 요약 목록 (최신순)."""
    return repo.list_summaries(limit=limit)


@router.get("/experiments/{experiment_id}", response_model=ExperimentResult)
def get_experiment(experiment_id: str) -> ExperimentResult:
    """특정 실험의 전체 결과."""
    result = repo.get(experiment_id)
    if result is None:
        raise HTTPException(status_code=404, detail="experiment not found")
    return result


@router.delete("/experiments/{experiment_id}", status_code=204, response_class=Response)
def delete_experiment(experiment_id: str) -> Response:
    removed = repo.delete(experiment_id)
    if not removed:
        raise HTTPException(status_code=404, detail="experiment not found")
    return Response(status_code=204)


@router.delete("/experiments", status_code=204, response_class=Response)
def delete_all_experiments() -> Response:
    repo.delete_all()
    return Response(status_code=204)
