<script setup lang="ts">
import { RouterLink } from "vue-router";
</script>

<template>
  <nav class="border-b bg-white">
    <div class="mx-auto flex max-w-7xl items-center gap-6 px-6 py-3">
      <span class="text-sm font-semibold uppercase tracking-wider text-sky-700">
        Wind Turbine RUL
      </span>
      <div class="flex items-center gap-4 text-sm">
        <RouterLink
          to="/"
          class="text-slate-600 hover:text-sky-700"
          active-class="text-sky-700 font-semibold"
          exact-active-class="text-sky-700 font-semibold"
        >
          Runner
        </RouterLink>
        <RouterLink
          to="/compare"
          class="text-slate-600 hover:text-sky-700"
          active-class="text-sky-700 font-semibold"
        >
          Comparison
        </RouterLink>
      </div>
    </div>
  </nav>
</template>
