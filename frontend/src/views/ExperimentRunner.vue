<script setup lang="ts">
import { computed, onMounted, reactive } from "vue";

import FilterConfigForm from "@/components/forms/FilterConfigForm.vue";
import HealthIndexChart from "@/components/charts/HealthIndexChart.vue";
import RulPredictionChart from "@/components/charts/RulPredictionChart.vue";
import type { ExperimentRequest, FilterParams } from "@/api/types";
import { useCatalogStore } from "@/stores/useCatalogStore";
import { useExperimentStore } from "@/stores/useExperimentStore";

const catalog = useCatalogStore();
const experiment = useExperimentStore();

const form = reactive<ExperimentRequest>({
  turbine_id: 1,
  data_length: 200,
  seed: 42,
  filter_params: {
    filter_type: "basic",
    n_particles: 1000,
    process_noise: 5.0,
    measurement_noise: 0.1,
    resample_threshold: 0.5,
  },
  degradation_model: "linear",
  observation_model: "linear",
  initial_rul_range: [400, 500],
  preprocess: {
    enabled: true,
    smoothing_window: 5,
    outlier_threshold: 3.0,
  },
});

function updateFilter(value: FilterParams) {
  form.filter_params = value;
}

async function submit() {
  await experiment.run(form);
}

async function submitStream() {
  await experiment.runStream(form);
}

function cancelStream() {
  experiment.cancel();
}

// 실시간 진행 중에는 progress 버퍼를 그래프 소스로 사용.
const chartSource = computed(() => {
  if (experiment.streaming && experiment.progress.rul.length > 0) {
    const n = experiment.progress.rul.length;
    return {
      timestamps: Array.from({ length: n }, (_, i) => i),
      rul_true: null as number[] | null,
      rul_pred: experiment.progress.rul,
      uncertainty: experiment.progress.std,
      health_index: experiment.progress.health_index,
    };
  }
  const r = experiment.result;
  if (!r) return null;
  return {
    timestamps: r.timestamps,
    rul_true: r.rul_true,
    rul_pred: r.rul_pred,
    uncertainty: r.uncertainty,
    health_index: r.health_index,
  };
});

const progressPct = computed(() => {
  const p = experiment.progress;
  if (!p.total) return 0;
  return Math.min(100, Math.round((p.step / p.total) * 100));
});

const isMultiModel = computed(() => form.filter_params.filter_type === "multi_model");

onMounted(() => {
  catalog.load();
});
</script>

<template>
  <main class="mx-auto max-w-7xl space-y-6 p-6">
    <header class="flex items-end justify-between border-b pb-4">
      <div>
        <h1 class="text-2xl font-bold text-slate-800">Wind Turbine RUL Dashboard</h1>
        <p class="text-sm text-slate-500">Phase 3 — 실시간 Particle Filter 스트리밍</p>
      </div>
      <span v-if="experiment.result" class="text-xs text-slate-400">
        last: {{ experiment.result.experiment_id.slice(0, 8) }}
      </span>
    </header>

    <section class="grid gap-6 lg:grid-cols-[360px_1fr]">
      <aside class="space-y-4 rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
        <h2 class="text-lg font-semibold text-slate-700">설정</h2>

        <div class="grid grid-cols-2 gap-3">
          <label class="block text-sm">
            <span class="text-slate-600">turbine_id</span>
            <input
              v-model.number="form.turbine_id"
              type="number"
              min="1"
              class="mt-1 w-full rounded border-slate-300 text-sm"
            />
          </label>
          <label class="block text-sm">
            <span class="text-slate-600">data_length</span>
            <input
              v-model.number="form.data_length"
              type="number"
              min="10"
              max="10000"
              class="mt-1 w-full rounded border-slate-300 text-sm"
            />
          </label>
          <label class="block text-sm">
            <span class="text-slate-600">seed</span>
            <input
              v-model.number="form.seed"
              type="number"
              class="mt-1 w-full rounded border-slate-300 text-sm"
            />
          </label>
          <label class="block text-sm">
            <span class="text-slate-600">degradation_model</span>
            <select
              v-model="form.degradation_model"
              class="mt-1 w-full rounded border-slate-300 text-sm"
            >
              <option value="linear">linear</option>
              <option value="exponential">exponential</option>
              <option value="weibull">weibull</option>
            </select>
          </label>
        </div>

        <FilterConfigForm :model-value="form.filter_params" @update:model-value="updateFilter" />

        <div class="flex gap-2">
          <button
            type="button"
            :disabled="experiment.running"
            class="flex-1 rounded-md bg-slate-700 px-4 py-2 text-sm font-medium text-white shadow-sm transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:bg-slate-400"
            @click="submit"
          >
            {{ experiment.running && !experiment.streaming ? "실행 중..." : "동기 실행" }}
          </button>
          <button
            type="button"
            :disabled="experiment.running || isMultiModel"
            :title="isMultiModel ? 'multi_model은 스트리밍 미지원' : ''"
            class="flex-1 rounded-md bg-sky-600 px-4 py-2 text-sm font-medium text-white shadow-sm transition hover:bg-sky-700 disabled:cursor-not-allowed disabled:bg-slate-400"
            @click="submitStream"
          >
            스트림 실행
          </button>
        </div>

        <button
          v-if="experiment.streaming"
          type="button"
          class="w-full rounded-md border border-red-500 px-3 py-1.5 text-xs text-red-600 hover:bg-red-50"
          @click="cancelStream"
        >
          취소
        </button>

        <div v-if="experiment.streaming || (experiment.progress.step > 0 && !experiment.result)" class="space-y-1 pt-2">
          <div class="flex items-center justify-between text-xs text-slate-500">
            <span>진행률</span>
            <span class="font-mono">{{ experiment.progress.step }} / {{ experiment.progress.total }} ({{ progressPct }}%)</span>
          </div>
          <div class="h-2 w-full overflow-hidden rounded-full bg-slate-200">
            <div
              class="h-full bg-sky-500 transition-all"
              :style="{ width: progressPct + '%' }"
            />
          </div>
        </div>

        <p v-if="experiment.error" class="rounded bg-red-50 p-2 text-xs text-red-700">
          {{ experiment.error }}
        </p>
      </aside>

      <section class="space-y-4">
        <div v-if="!chartSource" class="rounded-lg border border-dashed border-slate-300 p-10 text-center text-sm text-slate-500">
          좌측에서 설정 후 "스트림 실행" 을 눌러 실시간 진행을 확인하세요.
        </div>

        <template v-else>
          <div class="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
            <RulPredictionChart
              :timestamps="chartSource.timestamps"
              :rul-true="chartSource.rul_true"
              :rul-pred="chartSource.rul_pred"
              :uncertainty="chartSource.uncertainty"
            />
          </div>

          <div class="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
            <HealthIndexChart
              :timestamps="chartSource.timestamps"
              :health-index="chartSource.health_index"
            />
          </div>

          <div v-if="experiment.result" class="rounded-lg border border-slate-200 bg-white p-4 shadow-sm">
            <h3 class="mb-2 text-sm font-semibold text-slate-700">성능 지표</h3>
            <dl class="grid grid-cols-2 gap-2 text-sm sm:grid-cols-4">
              <div
                v-for="(v, k) in experiment.result.metrics"
                :key="k"
                class="rounded bg-slate-50 p-2"
              >
                <dt class="text-xs uppercase tracking-wide text-slate-500">{{ k }}</dt>
                <dd class="font-mono text-slate-800">
                  {{ v === null ? "—" : Number(v).toFixed(3) }}
                </dd>
              </div>
            </dl>
          </div>
        </template>
      </section>
    </section>
  </main>
</template>
