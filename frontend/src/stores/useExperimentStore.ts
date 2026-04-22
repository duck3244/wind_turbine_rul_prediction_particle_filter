import { defineStore } from "pinia";
import { computed, ref } from "vue";

import {
  deleteAllExperiments,
  deleteExperiment,
  getExperiment,
  listExperiments,
  runExperiment,
} from "@/api/experiments";
import { streamExperiment, type StreamEvent } from "@/api/stream";
import type {
  ExperimentRequest,
  ExperimentResult,
  ExperimentSummary,
} from "@/api/types";

export interface LiveProgress {
  step: number;
  total: number;
  rul: number[];
  std: number[];
  ess: number[];
  health_index: number[];
  last_resampled_at: number | null;
}

export interface HistoryEntry {
  result: ExperimentResult;
  color: string;
  label: string;
}

// 실험에 배정할 색상 팔레트 (Tailwind 기반).
const PALETTE = [
  "#0284c7",
  "#dc2626",
  "#16a34a",
  "#9333ea",
  "#ea580c",
  "#0d9488",
  "#c026d3",
  "#ca8a04",
];

// hex id → 팔레트 인덱스 (재시작/새로고침 후에도 같은 id 는 같은 색).
function colorFor(id: string): string {
  let h = 0;
  for (let i = 0; i < id.length; i++) h = (h * 31 + id.charCodeAt(i)) | 0;
  return PALETTE[Math.abs(h) % PALETTE.length];
}

function labelFor(s: { filter_type: string; data_length: number; seed: number | null }): string {
  return `${s.filter_type} · len=${s.data_length} · seed=${s.seed ?? "-"}`;
}

function emptyProgress(): LiveProgress {
  return {
    step: 0,
    total: 0,
    rul: [],
    std: [],
    ess: [],
    health_index: [],
    last_resampled_at: null,
  };
}

export const useExperimentStore = defineStore("experiment", () => {
  // ---- single-run state ----
  const result = ref<ExperimentResult | null>(null);
  const running = ref(false);
  const error = ref<string | null>(null);

  // ---- streaming state ----
  const streaming = ref(false);
  const progress = ref<LiveProgress>(emptyProgress());
  let currentHandle: { cancel: () => void } | null = null;

  // ---- persistent history ----
  const summaries = ref<ExperimentSummary[]>([]);
  const cache = ref<Map<string, ExperimentResult>>(new Map());
  const selectedIds = ref<Set<string>>(new Set());
  const historyLoading = ref(false);

  const selectedEntries = computed<HistoryEntry[]>(() => {
    const entries: HistoryEntry[] = [];
    for (const id of selectedIds.value) {
      const full = cache.value.get(id);
      if (!full) continue;
      entries.push({ result: full, color: colorFor(id), label: labelFor(full.config as any) });
    }
    return entries;
  });

  function summaryEntry(s: ExperimentSummary) {
    return { summary: s, color: colorFor(s.experiment_id), label: labelFor(s) };
  }

  async function loadHistory() {
    historyLoading.value = true;
    try {
      summaries.value = await listExperiments();
    } catch (e) {
      error.value = e instanceof Error ? e.message : String(e);
    } finally {
      historyLoading.value = false;
    }
  }

  async function ensureLoaded(id: string): Promise<ExperimentResult | null> {
    const cached = cache.value.get(id);
    if (cached) return cached;
    try {
      const full = await getExperiment(id);
      cache.value.set(id, full);
      return full;
    } catch (e) {
      error.value = e instanceof Error ? e.message : String(e);
      return null;
    }
  }

  async function toggleSelected(id: string) {
    if (selectedIds.value.has(id)) {
      const next = new Set(selectedIds.value);
      next.delete(id);
      selectedIds.value = next;
      return;
    }
    // 선택 시 full result 가 없으면 lazy-load.
    await ensureLoaded(id);
    const next = new Set(selectedIds.value);
    next.add(id);
    selectedIds.value = next;
  }

  function registerResult(res: ExperimentResult) {
    cache.value.set(res.experiment_id, res);
    // 목록에 이미 있으면 교체, 없으면 prepend.
    const existingIdx = summaries.value.findIndex(
      (s) => s.experiment_id === res.experiment_id,
    );
    const summary: ExperimentSummary = {
      experiment_id: res.experiment_id,
      created_at: res.created_at,
      filter_type: res.config.filter_params.filter_type,
      data_length: res.config.data_length,
      seed: res.config.seed,
      metrics: {
        mae: res.metrics.mae ?? null,
        rmse: res.metrics.rmse ?? null,
        accuracy_25h: res.metrics.accuracy_25h ?? null,
        overall_score: res.metrics.overall_score ?? null,
      },
    };
    if (existingIdx >= 0) {
      summaries.value.splice(existingIdx, 1, summary);
    } else {
      summaries.value = [summary, ...summaries.value];
    }
    // 새 실험은 기본 선택.
    const next = new Set(selectedIds.value);
    next.add(res.experiment_id);
    selectedIds.value = next;
  }

  async function run(req: ExperimentRequest) {
    running.value = true;
    error.value = null;
    try {
      const res = await runExperiment(req);
      result.value = res;
      registerResult(res);
    } catch (e) {
      error.value = e instanceof Error ? e.message : String(e);
    } finally {
      running.value = false;
    }
  }

  async function runStream(req: ExperimentRequest) {
    streaming.value = true;
    running.value = true;
    error.value = null;
    result.value = null;
    progress.value = emptyProgress();

    const handle = streamExperiment(req, (ev: StreamEvent) => {
      switch (ev.type) {
        case "start":
          progress.value.total = ev.total;
          break;
        case "step":
          progress.value.step = ev.step + 1;
          progress.value.total = ev.total;
          progress.value.rul.push(ev.rul);
          progress.value.std.push(ev.std);
          progress.value.ess.push(ev.ess);
          progress.value.health_index.push(ev.health_index);
          if (ev.resampled) progress.value.last_resampled_at = ev.step;
          break;
        case "done":
          result.value = ev.result;
          registerResult(ev.result);
          break;
        case "error":
          error.value = ev.message;
          break;
      }
    });
    currentHandle = handle;

    try {
      await handle.done;
    } catch (e) {
      if ((e as Error).name !== "AbortError") {
        error.value = e instanceof Error ? e.message : String(e);
      }
    } finally {
      currentHandle = null;
      streaming.value = false;
      running.value = false;
    }
  }

  function cancel() {
    currentHandle?.cancel();
  }

  async function removeFromHistory(id: string) {
    try {
      await deleteExperiment(id);
    } catch (e) {
      error.value = e instanceof Error ? e.message : String(e);
      return;
    }
    summaries.value = summaries.value.filter((s) => s.experiment_id !== id);
    cache.value.delete(id);
    if (selectedIds.value.has(id)) {
      const next = new Set(selectedIds.value);
      next.delete(id);
      selectedIds.value = next;
    }
  }

  async function clearHistory() {
    try {
      await deleteAllExperiments();
    } catch (e) {
      error.value = e instanceof Error ? e.message : String(e);
      return;
    }
    summaries.value = [];
    cache.value = new Map();
    selectedIds.value = new Set();
  }

  function reset() {
    result.value = null;
    error.value = null;
    progress.value = emptyProgress();
  }

  return {
    // single-run state
    result,
    running,
    streaming,
    progress,
    error,
    // history
    summaries,
    selectedIds,
    selectedEntries,
    historyLoading,
    summaryEntry,
    // actions
    run,
    runStream,
    cancel,
    reset,
    loadHistory,
    toggleSelected,
    removeFromHistory,
    clearHistory,
  };
});
