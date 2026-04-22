<script setup lang="ts">
import { computed } from "vue";
import VChart from "vue-echarts";
import type { EChartsOption } from "echarts";

const props = defineProps<{
  timestamps: number[];
  healthIndex: number[];
}>();

const option = computed<EChartsOption>(() => ({
  title: { text: "건강 지수", left: "center", textStyle: { fontSize: 14 } },
  tooltip: { trigger: "axis" },
  grid: { left: 40, right: 20, top: 40, bottom: 40 },
  xAxis: { type: "value", name: "Time Step" },
  yAxis: { type: "value", name: "HI", min: 0, max: 1 },
  series: [
    {
      name: "Health Index",
      type: "line",
      data: props.timestamps.map((x, i) => [x, props.healthIndex[i]]),
      lineStyle: { width: 2, color: "#dc2626" },
      symbol: "none",
      markLine: {
        data: [{ yAxis: 0.8, lineStyle: { color: "#dc2626", type: "dashed" } }],
      },
    },
  ],
}));
</script>

<template>
  <div class="h-64 w-full">
    <v-chart :option="option" autoresize />
  </div>
</template>
