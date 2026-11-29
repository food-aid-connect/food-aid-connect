<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { getApiMeStats, type PersonalStatsSchema } from '@/api/generated'

const stats = ref<PersonalStatsSchema | null>(null)
const loading = ref(true)
const loadFailed = ref(false)

async function loadStats() {
  loading.value = true
  loadFailed.value = false

  try {
    const { data } = await getApiMeStats({ throwOnError: true })
    stats.value = data
  } catch {
    loadFailed.value = true
  } finally {
    loading.value = false
  }
}

onMounted(loadStats)
</script>

<template>
  <section class="impact-stats">
    <h2>Your impact</h2>

    <p v-if="loading" role="status">Loading your impact…</p>

    <div v-else-if="loadFailed">
      <p role="alert">Could not load your impact.</p>
      <button type="button" @click="loadStats">Try again</button>
    </div>

    <dl v-else-if="stats">
      <template v-if="stats.role === 'donor'">
        <dt>Batches posted</dt>
        <dd>{{ stats.batches_posted ?? 0 }}</dd>
        <dt>Batches reserved or collected</dt>
        <dd>{{ stats.batches_reserved_or_collected ?? 0 }}</dd>
      </template>

      <template v-if="stats.role === 'charity'">
        <dt>Reservations</dt>
        <dd>{{ stats.reservations ?? 0 }}</dd>
      </template>

      <dt>Food reserved or collected</dt>
      <dd>{{ stats.total_kg }} kg</dd>
    </dl>
  </section>
</template>

<style scoped>
.impact-stats {
  min-width: 0;
  margin-block: 1.5rem;
  padding: 1rem;
  border: 1px solid var(--color-border);
  border-radius: 0.5rem;
}

dl {
  display: grid;
  gap: 0.5rem;
  margin-top: 0.5rem;
}

dt {
  font-weight: 600;
}

dd {
  margin: 0;
}

button {
  margin-top: 0.5rem;
  padding: 0.4rem 0.75rem;
  color: var(--color-text);
  background: var(--color-background);
  border: 1px solid var(--color-border);
  border-radius: 0.25rem;
  cursor: pointer;
}
</style>