<script setup lang="ts">
import { computed } from "vue";
import VChart from "vue-echarts";
import type { EChartsOption } from "echarts";

import type { HistoryEntry } from "@/stores/useExperimentStore";

const props = defineProps<{
  entries: HistoryEntry[];
  showGroundTruth?: boolean;
}>();

const option = computed<EChartsOption>(() => {
  const series: EChartsOption["series"] = [];

  for (const entry of props.entries) {
    const { result, color, label } = entry;
    const ts = result.timestamps;
    series.push({
      name: label,
      type: "line",
      data: ts.map((x, i) => [x, result.rul_pred[i]]),
      lineStyle: { width: 2, color },
      itemStyle: { color },
      symbol: "none",
    });
  }

  // ground truth는 하나만 오버레이 (첫 실험 기준, 있을 때).
  if (props.showGroundTruth !== false) {
    const withTruth = props.entries.find((e) => e.result.rul_true);
    if (withTruth && withTruth.result.rul_true) {
      const ts = withTruth.result.timestamps;
      series.push({
        name: "실제 RUL",
        type: "line",
        data: ts.map((x, i) => [x, withTruth.result.rul_true![i]]),
        lineStyle: { width: 2, color: "#0f172a", type: "dashed" },
        symbol: "none",
      });
    }
  }

  return {
    title: { text: "RUL 예측 비교", left: "center", textStyle: { fontSize: 14 } },
    tooltip: { trigger: "axis" },
    legend: {
      bottom: 0,
      type: "scroll",
    },
    grid: { left: 40, right: 20, top: 40, bottom: 60 },
    xAxis: { type: "value", name: "Time Step" },
    yAxis: { type: "value", name: "RUL (h)", min: 0 },
    dataZoom: [{ type: "inside" }],
    series,
  };
});
</script>

<template>
  <div class="h-96 w-full">
    <v-chart v-if="entries.length" :option="option" autoresize />
    <div
      v-else
      class="flex h-full items-center justify-center text-sm text-slate-400"
    >
      선택된 실험이 없습니다.
    </div>
  </div>
</template>
