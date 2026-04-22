import numpy as np
import pytest

from particle_filter import ParticleFilterRUL, AdaptiveParticleFilter
from utils import set_global_seed


@pytest.fixture
def pf():
    set_global_seed(0)
    f = ParticleFilterRUL(n_particles=500, process_noise=1.0, measurement_noise=0.05)
    f.initialize_particles((400, 500))
    return f


def test_initialize_particles_uniform(pf):
    assert pf.particles.shape == (500,)
    assert pf.weights.shape == (500,)
    assert np.isclose(pf.weights.sum(), 1.0)
    assert pf.particles.min() >= 400
    assert pf.particles.max() <= 500


def test_initialize_particles_invalid_distribution():
    f = ParticleFilterRUL(n_particles=100)
    with pytest.raises(ValueError):
        f.initialize_particles((0, 1), distribution="unsupported")


def test_predict_reduces_rul_on_average(pf):
    before = pf.particles.mean()
    pf.predict(dt=1.0, degradation_model="linear")
    after = pf.particles.mean()
    # 선형 열화는 평균적으로 RUL을 줄여야 함 (단일 스텝에서 약 1 정도)
    assert after < before


def test_predict_respects_nonneg_lower_bound():
    set_global_seed(0)
    f = ParticleFilterRUL(n_particles=100, process_noise=0.1)
    f.initialize_particles((0, 1))
    f.predict(dt=10.0)
    assert (f.particles >= 0).all()


def test_update_preserves_normalization(pf):
    pf.update(health_index=0.3)
    assert np.isclose(pf.weights.sum(), 1.0)
    assert np.isfinite(pf.weights).all()


def test_update_recovers_from_zero_likelihood(pf):
    # 모든 파티클이 관측값과 매우 멀어 likelihood가 사실상 0인 극단적 상황
    pf.particles = np.full(pf.n_particles, 1e6)
    pf.update(health_index=1.0)
    # NaN이나 0이 아니라 균등 가중치로 복구되어야 함
    assert np.isclose(pf.weights.sum(), 1.0)
    assert np.isfinite(pf.weights).all()
    expected = 1.0 / pf.n_particles
    assert np.allclose(pf.weights, expected)


def test_ess_bounds(pf):
    # 초기 균등 분포에서 ESS는 n_particles와 같아야 함
    assert pytest.approx(pf.calculate_ess(), rel=1e-9) == pf.n_particles


def test_estimate_returns_mean_and_std(pf):
    rul, std = pf.estimate()
    assert 400 <= rul <= 500
    assert std > 0


def test_resample_restores_uniform_weights():
    set_global_seed(0)
    f = ParticleFilterRUL(n_particles=200, resample_threshold=1.0)  # 항상 리샘플
    f.initialize_particles((100, 200))
    # 가중치 비대칭 생성
    f.weights = np.linspace(0.1, 1.0, f.n_particles)
    f.weights /= f.weights.sum()
    resampled = f.resample(method="systematic")
    assert resampled is True
    assert np.allclose(f.weights, 1.0 / f.n_particles)


def test_run_filter_output_shapes():
    set_global_seed(0)
    f = ParticleFilterRUL(n_particles=200)
    f.initialize_particles((400, 500))
    health = np.linspace(0.1, 0.9, 30)
    rul, unc = f.run_filter(health)
    assert rul.shape == (30,)
    assert unc.shape == (30,)
    assert np.isfinite(rul).all()
    assert (unc >= 0).all()


def test_adaptive_filter_respects_particle_bounds():
    set_global_seed(0)
    f = AdaptiveParticleFilter(
        initial_particles=300, min_particles=50, max_particles=500, process_noise=0.5
    )
    f.initialize_particles((300, 500))
    health = np.linspace(0.0, 0.9, 40)
    f.run_filter(health)
    assert 50 <= f.n_particles <= 500


def test_on_step_called_for_every_sample():
    set_global_seed(0)
    f = ParticleFilterRUL(n_particles=100)
    f.initialize_particles((400, 500))
    health = np.linspace(0.1, 0.7, 20)
    events: list[dict] = []
    f.run_filter(health, on_step=lambda i, payload: events.append(payload))
    assert len(events) == 20
    assert events[0]["step"] == 0
    assert events[-1]["step"] == 19
    assert all(e["total"] == 20 for e in events)
    assert all("rul" in e and "std" in e and "ess" in e for e in events)


def test_cancel_event_stops_run_early():
    import threading
    set_global_seed(0)
    f = ParticleFilterRUL(n_particles=100)
    f.initialize_particles((400, 500))
    health = np.linspace(0.1, 0.7, 50)
    cancel = threading.Event()
    events: list[dict] = []

    def hook(i, payload):
        events.append(payload)
        if i >= 4:
            cancel.set()

    rul, unc = f.run_filter(health, on_step=hook, cancel_event=cancel)
    assert len(events) == 5
    assert rul.shape == (5,)
    assert unc.shape == (5,)


def test_on_step_exception_does_not_crash_filter():
    set_global_seed(0)
    f = ParticleFilterRUL(n_particles=100)
    f.initialize_particles((400, 500))
    health = np.linspace(0.1, 0.5, 10)

    def bad(i, payload):
        raise RuntimeError("boom")

    rul, unc = f.run_filter(health, on_step=bad)
    assert rul.shape == (10,)
    assert unc.shape == (10,)
