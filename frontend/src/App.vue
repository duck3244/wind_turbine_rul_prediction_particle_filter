<script setup lang="ts">
import { onMounted } from "vue";
import { RouterView } from "vue-router";

import TopNav from "@/components/layout/TopNav.vue";
import { useExperimentStore } from "@/stores/useExperimentStore";

const store = useExperimentStore();

onMounted(() => {
  store.loadHistory();
});
</script>

<template>
  <div class="min-h-full bg-slate-50 text-slate-900">
    <TopNav />
    <RouterView />
  </div>
</template>
