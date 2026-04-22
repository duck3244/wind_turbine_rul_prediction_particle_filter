// 백엔드 Pydantic 스키마와 1:1 대응하는 타입. 수기 유지보수.
// 장기적으로는 OpenAPI → openapi-typescript-codegen 으로 자동 생성 전환 예정.

export type FilterType = "basic" | "adaptive" | "multi_model";
export type DegradationModel = "linear" | "exponential" | "weibull";
export type ObservationModel = "linear" | "exponential";

export interface BasicFilterParams {
  filter_type: "basic";
  n_particles: number;
  process_noise: number;
  measurement_noise: number;
  resample_threshold: number;
}

export interface AdaptiveFilterParams {
  filter_type: "adaptive";
  initial_particles: number;
  min_particles: number;
  max_particles: number;
  process_noise: number;
  measurement_noise: number;
  resample_threshold: number;
}

export interface MultiModelFilterParams {
  filter_type: "multi_model";
  models: DegradationModel[];
  n_particles_per_model: number;
  process_noise: number;
  measurement_noise: number;
  resample_threshold: number;
}

export type FilterParams =
  | BasicFilterParams
  | AdaptiveFilterParams
  | MultiModelFilterParams;

export interface PreprocessOptions {
  enabled: boolean;
  smoothing_window: number;
  outlier_threshold: number;
}

export interface ExperimentRequest {
  turbine_id: number;
  data_length: number;
  seed: number | null;
  filter_params: FilterParams;
  degradation_model: DegradationModel;
  observation_model: ObservationModel;
  initial_rul_range: [number, number];
  preprocess: PreprocessOptions;
}

export interface SensorSeries {
  temperature: number[];
  vibration: number[];
  current: number[];
  voltage: number[];
  power_output: number[];
}

export interface FilterStats {
  total_steps?: number | null;
  resampling_rate?: number | null;
  average_ess?: number | null;
  min_ess?: number | null;
  max_ess?: number | null;
  final_rul_estimate?: number | null;
  final_uncertainty?: number | null;
  average_uncertainty?: number | null;
}

export interface ExperimentResult {
  experiment_id: string;
  created_at: string;
  config: ExperimentRequest;
  timestamps: number[];
  sensor: SensorSeries;
  health_index: number[];
  rul_true: number[] | null;
  rul_pred: number[];
  uncertainty: number[];
  metrics: Record<string, number | null>;
  filter_stats: FilterStats;
}

export interface FilterCatalogEntry {
  filter_type: FilterType;
  display_name: string;
  defaults: Record<string, unknown>;
}

export interface MetaResponse {
  filters: FilterCatalogEntry[];
  degradation_models: DegradationModel[];
  observation_models: ObservationModel[];
}

export interface ExperimentSummary {
  experiment_id: string;
  created_at: string;
  filter_type: FilterType;
  data_length: number;
  seed: number | null;
  metrics: Record<string, number | null>;
}
