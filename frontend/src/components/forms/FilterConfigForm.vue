<script setup lang="ts">
import { computed } from "vue";
import type {
  AdaptiveFilterParams,
  BasicFilterParams,
  FilterParams,
  FilterType,
  MultiModelFilterParams,
} from "@/api/types";

const props = defineProps<{
  modelValue: FilterParams;
}>();
const emit = defineEmits<{
  "update:modelValue": [value: FilterParams];
}>();

// FilterParams는 discriminated union이라 `keyof`가 공통 키로 좁혀진다.
// 타입별 전용 필드(n_particles, initial_particles 등) 갱신을 허용하기 위해 느슨하게 둔다.
// FilterParams는 discriminated union이라 `keyof`가 공통 키로 좁혀진다.
// 타입별 전용 필드 갱신을 허용하기 위해 unknown 경유로 느슨하게 캐스팅한다.
function update(key: string, value: unknown) {
  const next = { ...(props.modelValue as unknown as Record<string, unknown>), [key]: value };
  emit("update:modelValue", next as unknown as FilterParams);
}

function switchType(t: FilterType) {
  const defaults: Record<FilterType, FilterParams> = {
    basic: {
      filter_type: "basic",
      n_particles: 1000,
      process_noise: 5.0,
      measurement_noise: 0.1,
      resample_threshold: 0.5,
    },
    adaptive: {
      filter_type: "adaptive",
      initial_particles: 1000,
      min_particles: 100,
      max_particles: 5000,
      process_noise: 5.0,
      measurement_noise: 0.1,
      resample_threshold: 0.5,
    },
    multi_model: {
      filter_type: "multi_model",
      models: ["linear", "exponential"],
      n_particles_per_model: 500,
      process_noise: 5.0,
      measurement_noise: 0.1,
      resample_threshold: 0.5,
    },
  };
  emit("update:modelValue", defaults[t]);
}

const isBasic = computed(() => props.modelValue.filter_type === "basic");
const isAdaptive = computed(() => props.modelValue.filter_type === "adaptive");
const isMulti = computed(() => props.modelValue.filter_type === "multi_model");

const basic = computed(() => props.modelValue as BasicFilterParams);
const adaptive = computed(() => props.modelValue as AdaptiveFilterParams);
const multi = computed(() => props.modelValue as MultiModelFilterParams);
</script>

<template>
  <div class="space-y-3">
    <label class="block text-sm font-medium text-slate-700">필터 타입</label>
    <div class="flex gap-2">
      <button
        v-for="t in (['basic', 'adaptive', 'multi_model'] as FilterType[])"
        :key="t"
        type="button"
        class="flex-1 rounded-md border px-3 py-2 text-sm transition"
        :class="
          modelValue.filter_type === t
            ? 'border-sky-600 bg-sky-50 text-sky-700'
            : 'border-slate-300 bg-white text-slate-600 hover:border-slate-400'
        "
        @click="switchType(t)"
      >
        {{ t }}
      </button>
    </div>

    <div v-if="isBasic" class="grid grid-cols-2 gap-3">
      <label class="block text-sm">
        <span class="text-slate-600">n_particles</span>
        <input
          type="number"
          :value="basic.n_particles"
          min="50"
          max="20000"
          class="mt-1 w-full rounded border-slate-300 text-sm"
          @input="update('n_particles', Number(($event.target as HTMLInputElement).value))"
        />
      </label>
      <label class="block text-sm">
        <span class="text-slate-600">process_noise</span>
        <input
          type="number"
          step="0.1"
          :value="basic.process_noise"
          class="mt-1 w-full rounded border-slate-300 text-sm"
          @input="update('process_noise', Number(($event.target as HTMLInputElement).value))"
        />
      </label>
      <label class="block text-sm">
        <span class="text-slate-600">measurement_noise</span>
        <input
          type="number"
          step="0.01"
          :value="basic.measurement_noise"
          class="mt-1 w-full rounded border-slate-300 text-sm"
          @input="update('measurement_noise', Number(($event.target as HTMLInputElement).value))"
        />
      </label>
      <label class="block text-sm">
        <span class="text-slate-600">resample_threshold</span>
        <input
          type="number"
          step="0.05"
          :value="basic.resample_threshold"
          class="mt-1 w-full rounded border-slate-300 text-sm"
          @input="update('resample_threshold', Number(($event.target as HTMLInputElement).value))"
        />
      </label>
    </div>

    <div v-if="isAdaptive" class="grid grid-cols-2 gap-3">
      <label class="block text-sm">
        <span class="text-slate-600">initial_particles</span>
        <input
          type="number"
          :value="adaptive.initial_particles"
          class="mt-1 w-full rounded border-slate-300 text-sm"
          @input="update('initial_particles', Number(($event.target as HTMLInputElement).value))"
        />
      </label>
      <label class="block text-sm">
        <span class="text-slate-600">min / max</span>
        <div class="mt-1 flex gap-2">
          <input
            type="number"
            :value="adaptive.min_particles"
            class="w-full rounded border-slate-300 text-sm"
            @input="update('min_particles', Number(($event.target as HTMLInputElement).value))"
          />
          <input
            type="number"
            :value="adaptive.max_particles"
            class="w-full rounded border-slate-300 text-sm"
            @input="update('max_particles', Number(($event.target as HTMLInputElement).value))"
          />
        </div>
      </label>
    </div>

    <div v-if="isMulti" class="grid grid-cols-2 gap-3">
      <label class="block text-sm">
        <span class="text-slate-600">models</span>
        <input
          type="text"
          :value="multi.models.join(',')"
          class="mt-1 w-full rounded border-slate-300 text-sm"
          @change="
            update(
              'models',
              ($event.target as HTMLInputElement).value
                .split(',')
                .map((m) => m.trim())
                .filter(Boolean) as MultiModelFilterParams['models'],
            )
          "
        />
      </label>
      <label class="block text-sm">
        <span class="text-slate-600">n_particles_per_model</span>
        <input
          type="number"
          :value="multi.n_particles_per_model"
          class="mt-1 w-full rounded border-slate-300 text-sm"
          @input="
            update('n_particles_per_model', Number(($event.target as HTMLInputElement).value))
          "
        />
      </label>
    </div>
  </div>
</template>
