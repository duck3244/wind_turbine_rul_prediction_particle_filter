"""
SQLite 영속화 레포지토리 + API CRUD 테스트.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture()
def client() -> TestClient:
    return TestClient(app)


def _run_one(client: TestClient, seed: int, n_particles: int = 100) -> str:
    r = client.post(
        "/api/experiments",
        json={
            "data_length": 30,
            "seed": seed,
            "filter_params": {"filter_type": "basic", "n_particles": n_particles},
        },
    )
    assert r.status_code == 200, r.text
    return r.json()["experiment_id"]


def test_run_persists_and_lists(client: TestClient):
    assert client.get("/api/experiments").json() == []

    id_a = _run_one(client, seed=0)
    id_b = _run_one(client, seed=1)

    summaries = client.get("/api/experiments").json()
    assert {s["experiment_id"] for s in summaries} == {id_a, id_b}
    # 목록은 최신순
    assert summaries[0]["experiment_id"] == id_b
    # 핵심 지표 subset이 포함되어 있어야 함
    assert "mae" in summaries[0]["metrics"]


def test_get_returns_full_result(client: TestClient):
    exp_id = _run_one(client, seed=0)
    r = client.get(f"/api/experiments/{exp_id}")
    assert r.status_code == 200
    body = r.json()
    assert body["experiment_id"] == exp_id
    assert len(body["rul_pred"]) == 30
    assert "sensor" in body


def test_get_not_found_returns_404(client: TestClient):
    r = client.get("/api/experiments/does-not-exist")
    assert r.status_code == 404


def test_delete_single(client: TestClient):
    exp_id = _run_one(client, seed=0)
    r = client.delete(f"/api/experiments/{exp_id}")
    assert r.status_code == 204
    assert client.get(f"/api/experiments/{exp_id}").status_code == 404
    assert client.get("/api/experiments").json() == []


def test_delete_missing_returns_404(client: TestClient):
    r = client.delete("/api/experiments/does-not-exist")
    assert r.status_code == 404


def test_delete_all(client: TestClient):
    _run_one(client, seed=0)
    _run_one(client, seed=1)
    r = client.delete("/api/experiments")
    assert r.status_code == 204
    assert client.get("/api/experiments").json() == []


def test_stream_also_persists(client: TestClient):
    import json
    payload = {
        "data_length": 15,
        "seed": 0,
        "filter_params": {"filter_type": "basic", "n_particles": 100},
    }
    with client.stream("POST", "/api/experiments/stream", json=payload) as resp:
        assert resp.status_code == 200
        events = [json.loads(l) for l in resp.iter_lines() if l]
    done = [e for e in events if e["type"] == "done"][0]
    exp_id = done["result"]["experiment_id"]

    r = client.get(f"/api/experiments/{exp_id}")
    assert r.status_code == 200
    assert len(r.json()["rul_pred"]) == 15


def test_repository_direct_roundtrip():
    """API 경유 없이 repo 계층을 직접 호출해도 정상 동작해야 한다."""
    from app.repositories import experiments as repo
    from app.api.schemas import (
        BasicFilterParams,
        ExperimentRequest,
        ExperimentResult,
        FilterStats,
        SensorSeries,
    )

    req = ExperimentRequest(
        data_length=10,
        filter_params=BasicFilterParams(n_particles=100),
    )
    N = 10
    result = ExperimentResult(
        experiment_id="abc123",
        created_at="2026-04-22T00:00:00+00:00",
        config=req,
        timestamps=list(range(N)),
        sensor=SensorSeries(
            temperature=[60.0] * N,
            vibration=[0.5] * N,
            current=[100.0] * N,
            voltage=[400.0] * N,
            power_output=[1500.0] * N,
        ),
        health_index=[i * 0.1 for i in range(N)],
        rul_true=[500.0 - i for i in range(N)],
        rul_pred=[499.0 - i for i in range(N)],
        uncertainty=[1.0] * N,
        metrics={"mae": 1.0, "rmse": 1.0, "accuracy_25h": 100.0},
        filter_stats=FilterStats(total_steps=N),
    )

    repo.save(result)
    summaries = repo.list_summaries()
    assert len(summaries) == 1
    assert summaries[0].experiment_id == "abc123"
    assert summaries[0].metrics.get("mae") == 1.0

    loaded = repo.get("abc123")
    assert loaded is not None
    assert loaded.rul_pred == result.rul_pred

    assert repo.delete("abc123") is True
    assert repo.delete("abc123") is False
    assert repo.get("abc123") is None
