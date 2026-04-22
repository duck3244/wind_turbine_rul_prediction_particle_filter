"""
FastAPI endpoint tests (Phase 1 MVP).
"""

import math

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


def test_health(client: TestClient) -> None:
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_meta_filters(client: TestClient) -> None:
    r = client.get("/api/meta/filters")
    assert r.status_code == 200
    body = r.json()
    types = {entry["filter_type"] for entry in body["filters"]}
    assert types == {"basic", "adaptive", "multi_model"}
    assert "linear" in body["degradation_models"]
    assert "exponential" in body["observation_models"]


def test_experiment_basic_happy_path(client: TestClient) -> None:
    r = client.post(
        "/api/experiments",
        json={
            "turbine_id": 1,
            "data_length": 80,
            "seed": 123,
            "filter_params": {
                "filter_type": "basic",
                "n_particles": 200,
                "process_noise": 5.0,
                "measurement_noise": 0.1,
                "resample_threshold": 0.5,
            },
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()

    # 구조 검증
    assert body["experiment_id"]
    assert len(body["rul_pred"]) == 80
    assert len(body["uncertainty"]) == 80
    assert len(body["health_index"]) == 80
    assert len(body["timestamps"]) == 80
    assert len(body["sensor"]["temperature"]) == 80

    # rul_true 존재 (시뮬레이션 데이터이므로)
    assert body["rul_true"] is not None
    assert len(body["rul_true"]) == 80

    # metrics 값 타입 검증 — NaN/Inf 대신 None 또는 유한한 float
    for key, val in body["metrics"].items():
        assert val is None or (isinstance(val, (int, float)) and math.isfinite(val)), \
            f"{key}={val} violates JSON-safe numeric invariant"


def test_experiment_multi_model_params(client: TestClient) -> None:
    r = client.post(
        "/api/experiments",
        json={
            "data_length": 40,
            "seed": 0,
            "filter_params": {
                "filter_type": "multi_model",
                "models": ["linear", "exponential"],
                "n_particles_per_model": 100,
                "process_noise": 3.0,
                "measurement_noise": 0.1,
                "resample_threshold": 0.5,
            },
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert len(body["rul_pred"]) == 40


def test_experiment_adaptive_params(client: TestClient) -> None:
    r = client.post(
        "/api/experiments",
        json={
            "data_length": 30,
            "seed": 0,
            "filter_params": {
                "filter_type": "adaptive",
                "initial_particles": 200,
                "min_particles": 50,
                "max_particles": 400,
                "process_noise": 5.0,
                "measurement_noise": 0.1,
                "resample_threshold": 0.5,
            },
        },
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert len(body["rul_pred"]) == 30


def test_experiment_rejects_unknown_filter_type(client: TestClient) -> None:
    r = client.post(
        "/api/experiments",
        json={
            "data_length": 20,
            "filter_params": {
                "filter_type": "nope",
                "n_particles": 100,
            },
        },
    )
    assert r.status_code == 422


def test_experiment_rejects_out_of_range_n_particles(client: TestClient) -> None:
    r = client.post(
        "/api/experiments",
        json={
            "data_length": 20,
            "filter_params": {
                "filter_type": "basic",
                "n_particles": 5,  # below minimum 50
            },
        },
    )
    assert r.status_code == 422


def test_experiment_stream_emits_steps_and_done(client: TestClient) -> None:
    import json
    payload = {
        "data_length": 20,
        "seed": 0,
        "filter_params": {"filter_type": "basic", "n_particles": 100},
    }
    with client.stream("POST", "/api/experiments/stream", json=payload) as resp:
        assert resp.status_code == 200
        events = []
        for line in resp.iter_lines():
            if not line:
                continue
            events.append(json.loads(line))

    assert events[0]["type"] == "start"
    assert events[0]["total"] == 20

    step_events = [e for e in events if e["type"] == "step"]
    assert len(step_events) == 20
    assert step_events[0]["step"] == 0
    assert step_events[-1]["step"] == 19
    assert all("rul" in e and "std" in e for e in step_events)

    done = [e for e in events if e["type"] == "done"]
    assert len(done) == 1
    assert done[0]["cancelled"] is False
    assert len(done[0]["result"]["rul_pred"]) == 20


def test_experiment_stream_rejects_multi_model(client: TestClient) -> None:
    import json
    payload = {
        "data_length": 10,
        "filter_params": {
            "filter_type": "multi_model",
            "models": ["linear", "exponential"],
            "n_particles_per_model": 100,
        },
    }
    with client.stream("POST", "/api/experiments/stream", json=payload) as resp:
        assert resp.status_code == 200
        events = [json.loads(line) for line in resp.iter_lines() if line]
    # start 이후 즉시 error 이벤트
    types = [e["type"] for e in events]
    assert "error" in types
    assert "step" not in types


def test_experiment_seed_is_reproducible(client: TestClient) -> None:
    payload = {
        "data_length": 30,
        "seed": 42,
        "filter_params": {"filter_type": "basic", "n_particles": 200},
    }
    a = client.post("/api/experiments", json=payload).json()
    b = client.post("/api/experiments", json=payload).json()
    assert a["sensor"]["temperature"] == b["sensor"]["temperature"]
    # 필터 내부에서 추가 노이즈를 쓰므로 RUL 예측값은 같지 않을 수 있다.
    # 최소한 시뮬레이션된 센서 시계열은 시드에 고정되어야 한다.
