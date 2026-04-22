<script setup lang="ts">
import { computed, onMounted } from "vue";
import { storeToRefs } from "pinia";

import ComparisonChart from "@/components/charts/ComparisonChart.vue";
import MetricsComparisonTable from "@/components/MetricsComparisonTable.vue";
import { useExperimentStore } from "@/stores/useExperimentStore";

const store = useExperimentStore();
const { summaries, selectedIds, selectedEntries, historyLoading } =
  storeToRefs(store);

const selectedCount = computed(() => selectedEntries.value.length);

function isSelected(id: string): boolean {
  return selectedIds.value.has(id);
}

onMounted(() => {
  store.loadHistory();
});
</script>

<template>
  <main class="mx-auto max-w-7xl space-y-6 p-6">
    <header class="flex items-end justify-between border-b pb-4">
      <div>
        <h1 class="text-2xl font-bold text-slate-800">실험 비교</h1>
        <p class="text-sm text-slate-500">
          DB 에 저장된 실험을 겹쳐 보며 성능 지표를 비교합니다.
        </p>
      </div>
      <div class="flex items-center gap-3 text-xs text-slate-500">
        <span>선택 {{ selectedCount }} / {{ summaries.length }}</span>
        <button
          v-if="summaries.length"
          type="button"
          class="rounded border border-red-500 px-2 py-1 text-red-600 hover:bg-red-50"
          @click="store.clearHistory()"
        >
          히스토리 비우기
        </button>
        <button
          type="button"
          class="rounded border border-slate-300 px-2 py-1 text-slate-600 hover:bg-slate-100"
          @click="store.loadHistory()"
        >
          새로고침
        </button>
      </div>
    </header>

    <section class="grid gap-6 lg:grid-cols-[320px_1fr]">
      <aside class="space-y-2 rounded-lg border border-slate-200 bg-white p-3 shadow-sm">
        <h2 class="px-1 text-xs uppercase tracking-wide text-slate-500">
          저장된 실험
        </h2>

        <div v-if="historyLoading" class="p-4 text-center text-xs text-slate-400">
          로딩 중...
        </div>

        <ul v-else-if="summaries.length" class="space-y-1">
          <li
            v-for="s in summaries"
            :key="s.experiment_id"
            class="flex items-start gap-2 rounded border px-2 py-1.5 text-sm transition"
            :class="
              isSelected(s.experiment_id)
                ? 'border-sky-200 bg-sky-50'
                : 'border-slate-200 bg-white hover:border-slate-300'
            "
          >
            <input
              type="checkbox"
              class="mt-1"
              :checked="isSelected(s.experiment_id)"
              @change="store.toggleSelected(s.experiment_id)"
            />
            <span
              class="mt-1 inline-block h-3 w-3 shrink-0 rounded-sm"
              :style="{ backgroundColor: store.summaryEntry(s).color }"
            />
            <div class="min-w-0 flex-1">
              <div class="truncate text-slate-800">{{ store.summaryEntry(s).label }}</div>
              <div class="flex items-center justify-between text-xs text-slate-400">
                <span class="font-mono">{{ s.experiment_id.slice(0, 8) }}</span>
                <button
                  type="button"
                  class="text-slate-400 transition hover:text-red-600"
                  @click="store.removeFromHistory(s.experiment_id)"
                >
                  ✕
                </button>
              </div>
              <div v-if="s.metrics?.mae !== undefined && s.metrics.mae !== null" class="mt-0.5 font-mono text-xs text-slate-500">
                MAE {{ Number(s.metrics.mae).toFixed(2) }}
              </div>
            </div>
          </li>
        </ul>

        <div v-else class="rounded border border-dashed border-slate-300 p-6 text-center text-xs text-slate-400">
          실험을 실행하면 여기에 나타납니다.
        </div>
      </aside>

      <section class="space-y-4">
        <div class="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
          <ComparisonChart :entries="selectedEntries" />
        </div>

        <MetricsComparisonTable :entries="selectedEntries" />
      </section>
    </section>
  </main>
</template>
