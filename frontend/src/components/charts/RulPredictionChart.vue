<script setup lang="ts">
import { computed } from "vue";
import VChart from "vue-echarts";
import type { EChartsOption } from "echarts";

const props = defineProps<{
  timestamps: number[];
  rulTrue: number[] | null;
  rulPred: number[];
  uncertainty: number[];
}>();

// ECharts의 confidence band: 두 개의 line + areaStyle (lower, upper-lower stacked)
const option = computed<EChartsOption>(() => {
  const lower = props.rulPred.map((v, i) =>
    Math.max(0, v - 2 * (props.uncertainty[i] ?? 0)),
  );
  const upper = props.rulPred.map((v, i) => v + 2 * (props.uncertainty[i] ?? 0));
  const bandWidth = upper.map((u, i) => u - lower[i]);

  const xs = props.timestamps;

  const series: EChartsOption["series"] = [
    // Stack용 lower — 투명
    {
      name: "lower",
      type: "line",
      data: xs.map((x, i) => [x, lower[i]]),
      lineStyle: { opacity: 0 },
      stack: "confidence",
      symbol: "none",
      showInLegend: false,
      tooltip: { show: false },
    } as any,
    // Band
    {
      name: "95% 신뢰구간",
      type: "line",
      data: xs.map((x, i) => [x, bandWidth[i]]),
      lineStyle: { opacity: 0 },
      areaStyle: { color: "rgba(14, 165, 233, 0.15)" },
      stack: "confidence",
      symbol: "none",
    },
    // 예측
    {
      name: "예측 RUL",
      type: "line",
      data: xs.map((x, i) => [x, props.rulPred[i]]),
      lineStyle: { width: 2, color: "#0284c7" },
      symbol: "none",
    },
  ];

  if (props.rulTrue) {
    series.push({
      name: "실제 RUL",
      type: "line",
      data: xs.map((x, i) => [x, props.rulTrue![i]]),
      lineStyle: { width: 2, color: "#16a34a", type: "dashed" },
      symbol: "none",
    });
  }

  return {
    title: { text: "RUL 예측", left: "center", textStyle: { fontSize: 14 } },
    tooltip: { trigger: "axis" },
    legend: { bottom: 0, data: ["예측 RUL", "실제 RUL", "95% 신뢰구간"] },
    grid: { left: 40, right: 20, top: 40, bottom: 50 },
    xAxis: { type: "value", name: "Time Step" },
    yAxis: { type: "value", name: "RUL (h)", min: 0 },
    dataZoom: [{ type: "inside" }],
    series,
  };
});
</script>

<template>
  <div class="h-80 w-full">
    <v-chart :option="option" autoresize />
  </div>
</template>
