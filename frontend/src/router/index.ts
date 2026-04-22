import { createRouter, createWebHistory, type RouteRecordRaw } from "vue-router";

import ExperimentRunner from "@/views/ExperimentRunner.vue";
import ComparisonView from "@/views/ComparisonView.vue";

const routes: RouteRecordRaw[] = [
  { path: "/", name: "runner", component: ExperimentRunner },
  { path: "/compare", name: "comparison", component: ComparisonView },
];

export const router = createRouter({
  history: createWebHistory(),
  routes,
});
