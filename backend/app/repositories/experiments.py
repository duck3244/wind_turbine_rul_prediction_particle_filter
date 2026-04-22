"""
Experiment 영속화 레포지토리.

* 저장 단위: 하나의 실험 실행 결과 (config + full ExperimentResult 를 JSON 으로).
* 목록 조회는 JSON 파싱 없이 summary 컬럼만 반환해 가볍게.
"""

from __future__ import annotations

from typing import List, Optional

import orjson

from app.api.schemas import ExperimentResult, ExperimentSummary
from app.core.json_utils import sanitize_json
from app.db import connection


def _dumps(obj) -> str:
    return orjson.dumps(sanitize_json(obj)).decode("utf-8")


_KEY_METRICS = ("mae", "rmse", "accuracy_25h", "overall_score")


def _pick_metrics(metrics: dict) -> dict:
    return {k: metrics.get(k) for k in _KEY_METRICS}


def save(result: ExperimentResult) -> None:
    req = result.config
    metrics_subset = _pick_metrics(result.metrics or {})
    with connection() as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO experiments
                (id, created_at, filter_type, data_length, seed, config, result, metrics)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                result.experiment_id,
                result.created_at,
                req.filter_params.filter_type,
                req.data_length,
                req.seed,
                _dumps(req.model_dump()),
                _dumps(result.model_dump()),
                _dumps(metrics_subset),
            ),
        )


def list_summaries(limit: int = 200) -> List[ExperimentSummary]:
    with connection() as conn:
        rows = conn.execute(
            """
            SELECT id, created_at, filter_type, data_length, seed, metrics
              FROM experiments
             ORDER BY created_at DESC
             LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [
        ExperimentSummary(
            experiment_id=r["id"],
            created_at=r["created_at"],
            filter_type=r["filter_type"],
            data_length=r["data_length"],
            seed=r["seed"],
            metrics=orjson.loads(r["metrics"]) if r["metrics"] else {},
        )
        for r in rows
    ]


def get(experiment_id: str) -> Optional[ExperimentResult]:
    with connection() as conn:
        row = conn.execute(
            "SELECT result FROM experiments WHERE id = ?",
            (experiment_id,),
        ).fetchone()
    if not row:
        return None
    return ExperimentResult.model_validate(orjson.loads(row["result"]))


def delete(experiment_id: str) -> bool:
    with connection() as conn:
        cur = conn.execute(
            "DELETE FROM experiments WHERE id = ?", (experiment_id,)
        )
    return cur.rowcount > 0


def delete_all() -> int:
    with connection() as conn:
        cur = conn.execute("DELETE FROM experiments")
    return cur.rowcount
