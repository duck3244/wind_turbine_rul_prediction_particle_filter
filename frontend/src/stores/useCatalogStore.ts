import { defineStore } from "pinia";
import { ref } from "vue";

import { fetchMeta } from "@/api/meta";
import type { MetaResponse } from "@/api/types";

export const useCatalogStore = defineStore("catalog", () => {
  const meta = ref<MetaResponse | null>(null);
  const loading = ref(false);
  const error = ref<string | null>(null);

  async function load(force = false) {
    if (meta.value && !force) return;
    loading.value = true;
    error.value = null;
    try {
      meta.value = await fetchMeta();
    } catch (e) {
      error.value = e instanceof Error ? e.message : String(e);
    } finally {
      loading.value = false;
    }
  }

  return { meta, loading, error, load };
});
