import { http } from "./client";
import type {
  ExperimentRequest,
  ExperimentResult,
  ExperimentSummary,
} from "./types";

export async function runExperiment(
  req: ExperimentRequest,
): Promise<ExperimentResult> {
  const { data } = await http.post<ExperimentResult>("/api/experiments", req);
  return data;
}

export async function listExperiments(): Promise<ExperimentSummary[]> {
  const { data } = await http.get<ExperimentSummary[]>("/api/experiments");
  return data;
}

export async function getExperiment(id: string): Promise<ExperimentResult> {
  const { data } = await http.get<ExperimentResult>(`/api/experiments/${id}`);
  return data;
}

export async function deleteExperiment(id: string): Promise<void> {
  await http.delete(`/api/experiments/${id}`);
}

export async function deleteAllExperiments(): Promise<void> {
  await http.delete("/api/experiments");
}
