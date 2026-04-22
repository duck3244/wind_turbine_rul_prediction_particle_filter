<script setup lang="ts">
import { computed } from "vue";

import type { HistoryEntry } from "@/stores/useExperimentStore";

const props = defineProps<{
  entries: HistoryEntry[];
}>();

// 프런트에서 굵게 보여줄 핵심 지표 화이트리스트.
const METRICS = [
  "mae",
  "rmse",
  "mape",
  "accuracy_10h",
  "accuracy_25h",
  "accuracy_50h",
  "r2_score",
  "overall_score",
] as const;

function fmt(v: number | null | undefined): string {
  if (v === null || v === undefined) return "—";
  if (!Number.isFinite(v)) return "—";
  return v.toFixed(2);
}

function best(metric: string): string | null {
  // 낮을수록 좋은 지표
  const lowerBetter = new Set(["mae", "rmse", "mape"]);
  let bestId: string | null = null;
  let bestVal = Number.POSITIVE_INFINITY;
  for (const e of props.entries) {
    const raw = e.result.metrics[metric];
    if (raw === null || raw === undefined || !Number.isFinite(raw)) continue;
    const v = lowerBetter.has(metric) ? raw : -raw;
    if (v < bestVal) {
      bestVal = v;
      bestId = e.result.experiment_id;
    }
  }
  return bestId;
}

const bestById = computed(() =>
  Object.fromEntries(METRICS.map((m) => [m, best(m)])),
);
</script>

<template>
  <div class="overflow-x-auto rounded-lg border border-slate-200 bg-white shadow-sm">
    <table class="min-w-full text-sm">
      <thead class="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
        <tr>
          <th class="px-3 py-2 text-left">실험</th>
          <th
            v-for="m in METRICS"
            :key="m"
            class="px-3 py-2 text-right font-medium"
          >
            {{ m }}
          </th>
        </tr>
      </thead>
      <tbody class="divide-y divide-slate-100">
        <tr v-for="e in entries" :key="e.result.experiment_id">
          <td class="whitespace-nowrap px-3 py-2">
            <div class="flex items-center gap-2">
              <span
                class="inline-block h-3 w-3 rounded-sm"
                :style="{ backgroundColor: e.color }"
              />
              <div>
                <div class="font-medium text-slate-800">{{ e.label }}</div>
                <div class="font-mono text-xs text-slate-400">
                  {{ e.result.experiment_id.slice(0, 8) }}
                </div>
              </div>
            </div>
          </td>
          <td
            v-for="m in METRICS"
            :key="m"
            class="px-3 py-2 text-right font-mono"
            :class="
              bestById[m] === e.result.experiment_id
                ? 'font-semibold text-emerald-700'
                : 'text-slate-700'
            "
          >
            {{ fmt(e.result.metrics[m] ?? null) }}
          </td>
        </tr>
        <tr v-if="!entries.length">
          <td :colspan="METRICS.length + 1" class="px-3 py-6 text-center text-slate-400">
            비교할 실험을 선택하세요.
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
