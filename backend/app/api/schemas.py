"""
Pydantic v2 스키마. filter_params 는 filter_type 을 discriminator 로 쓰는
태그드 유니온이다.
"""

from typing import Annotated, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# Filter-specific parameter schemas (discriminated by `filter_type`).
# ---------------------------------------------------------------------------

class _FilterParamsBase(BaseModel):
    model_config = ConfigDict(extra="forbid")

    process_noise: float = Field(5.0, gt=0.0, le=100.0)
    measurement_noise: float = Field(0.1, gt=0.0, le=10.0)
    resample_threshold: float = Field(0.5, gt=0.0, le=1.0)


class BasicFilterParams(_FilterParamsBase):
    filter_type: Literal["basic"] = "basic"
    n_particles: int = Field(1000, ge=50, le=20_000)


class AdaptiveFilterParams(_FilterParamsBase):
    filter_type: Literal["adaptive"] = "adaptive"
    initial_particles: int = Field(1000, ge=50, le=20_000)
    min_particles: int = Field(100, ge=10, le=20_000)
    max_particles: int = Field(5000, ge=100, le=50_000)


class MultiModelFilterParams(_FilterParamsBase):
    filter_type: Literal["multi_model"] = "multi_model"
    models: list[Literal["linear", "exponential", "weibull"]] = Field(
        default_factory=lambda: ["linear", "exponential"],
        min_length=1,
        max_length=3,
    )
    n_particles_per_model: int = Field(500, ge=50, le=10_000)


FilterParams = Annotated[
    Union[BasicFilterParams, AdaptiveFilterParams, MultiModelFilterParams],
    Field(discriminator="filter_type"),
]


# ---------------------------------------------------------------------------
# Request / response shapes.
# ---------------------------------------------------------------------------

class PreprocessOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool = True
    smoothing_window: int = Field(5, ge=1, le=100)
    outlier_threshold: float = Field(3.0, gt=0.0, le=10.0)


class ExperimentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    turbine_id: int = Field(1, ge=1, le=1000)
    data_length: int = Field(200, ge=10, le=10_000)
    seed: Optional[int] = Field(None, ge=0, le=2**31 - 1)

    filter_params: FilterParams = Field(default_factory=BasicFilterParams)

    degradation_model: Literal["linear", "exponential", "weibull"] = "linear"
    observation_model: Literal["linear", "exponential"] = "linear"

    initial_rul_range: tuple[float, float] = Field(
        default=(400.0, 500.0),
    )

    preprocess: PreprocessOptions = Field(default_factory=PreprocessOptions)


class SensorSeries(BaseModel):
    temperature: list[float]
    vibration: list[float]
    current: list[float]
    voltage: list[float]
    power_output: list[float]


class FilterStats(BaseModel):
    total_steps: Optional[int] = None
    resampling_rate: Optional[float] = None
    average_ess: Optional[float] = None
    min_ess: Optional[float] = None
    max_ess: Optional[float] = None
    final_rul_estimate: Optional[float] = None
    final_uncertainty: Optional[float] = None
    average_uncertainty: Optional[float] = None


class ExperimentResult(BaseModel):
    experiment_id: str
    created_at: str

    # 에코된 설정 (그래프 캡션에 사용)
    config: ExperimentRequest

    timestamps: list[float]
    sensor: SensorSeries
    health_index: list[float]

    rul_true: Optional[list[float]] = None
    rul_pred: list[float]
    uncertainty: list[float]

    metrics: dict[str, Optional[float]]
    filter_stats: FilterStats


class FilterCatalogEntry(BaseModel):
    filter_type: str
    display_name: str
    defaults: dict


class MetaResponse(BaseModel):
    filters: list[FilterCatalogEntry]
    degradation_models: list[str]
    observation_models: list[str]


class ExperimentSummary(BaseModel):
    """목록 조회용 경량 요약. 전체 시계열은 포함하지 않는다."""
    experiment_id: str
    created_at: str
    filter_type: str
    data_length: int
    seed: Optional[int] = None
    metrics: dict[str, Optional[float]] = Field(default_factory=dict)
