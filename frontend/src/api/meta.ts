import { http } from "./client";
import type { MetaResponse } from "./types";

export async function fetchMeta(): Promise<MetaResponse> {
  const { data } = await http.get<MetaResponse>("/api/meta/filters");
  return data;
}
