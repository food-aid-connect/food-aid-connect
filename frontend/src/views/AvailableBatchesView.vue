<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import {
  getApiBatches,
  getApiMeBatches,
  getApiMeReservations,
  postApiBatchesByBatchIdCollect,
  postApiBatchesByBatchIdReserve,
  type BatchOutSchema,
  type GetApiBatchesResponse,
} from '@/api/generated'
import { session } from '@/auth/session'

const props = withDefaults(defineProps<{ list?: 'available' | 'donations' | 'reservations' }>(), {
  list: 'available',
})
const lists = {
  available: {
    title: 'Available batches',
    empty: 'No batches are available right now.',
    load: () => getApiBatches({ query: { status: 'available' }, throwOnError: true }),
  },
  donations: {
    title: 'My donated batches',
    empty: 'You have no donated batches.',
    load: () => getApiMeBatches({ throwOnError: true }),
  },
  reservations: {
    title: 'My reservations',
    empty: 'You have no reservations.',
    load: () => getApiMeReservations({ throwOnError: true }),
  },
}
const list = computed(() => lists[props.list])
const statusLabels = new Map([
  ['available', 'Available'],
  ['reserved', 'Reserved'],
  ['collected', 'Collected'],
])

const batches = ref<GetApiBatchesResponse>([])
const loading = ref(true)
const loadFailed = ref(false)
const pendingReservations = reactive(new Set<number>())
const confirmedReservations = new Set<number>()
const reservationError = ref('')
const reservationConflict = ref(false)
const pendingCollections = reactive(new Set<number>())
const confirmedCollections = new Set<number>()
const collectionError = ref('')
let latestLoad = 0

async function loadBatches() {
  const load = ++latestLoad
  loading.value = true
  loadFailed.value = false

  try {
    const { data } = await list.value.load()
    if (load === latestLoad) {
      // A reservation can finish while a conflict refresh is in flight.
      batches.value = data.filter((batch) => batch.id == null || !confirmedReservations.has(batch.id))
      // A conflict refresh can return a snapshot taken before another collection succeeded.
      for (const batch of batches.value) {
        if (batch.id != null && confirmedCollections.has(batch.id)) batch.status = 'collected'
      }
    }
  } catch {
    if (load === latestLoad) loadFailed.value = true
  } finally {
    if (load === latestLoad) loading.value = false
  }
}

function canReserve(batch: BatchOutSchema) {
  return props.list === 'available' && session.user.value?.role === 'charity'
    && batch.status === 'available' && batch.id != null
}

const reservationErrors = {
  401: 'Please log in to reserve a batch.',
  403: 'Only charities can reserve batches.',
  404: 'This batch could not be found. Refresh the list and try again.',
} as const

async function reserveBatch(batch: BatchOutSchema) {
  const id = batch.id
  if (!canReserve(batch) || id == null || pendingReservations.has(id)) return

  pendingReservations.add(id)
  reservationError.value = ''
  reservationConflict.value = false

  try {
    const result = await postApiBatchesByBatchIdReserve({ path: { batch_id: id } })
    const status = result.response?.status

    if (result.data && result.response?.ok) {
      confirmedReservations.add(id)
      batches.value = batches.value.filter((batch) => batch.id !== id)
    } else if (status === 409) {
      reservationConflict.value = true
      await loadBatches()
    } else if (status === undefined) {
      reservationError.value = 'Could not connect to the server. Please try again.'
    } else if (status === 401 || status === 403 || status === 404) {
      reservationError.value = reservationErrors[status]
    } else {
      reservationError.value = 'Could not reserve this batch. Please try again.'
    }
  } finally {
    pendingReservations.delete(id)
  }
}

function canCollect(batch: BatchOutSchema) {
  return props.list === 'reservations' && session.user.value?.role === 'charity'
    && batch.status === 'reserved' && batch.id != null
}

const collectionErrors = {
  401: 'Please log in to collect a batch.',
  403: 'Only the charity that reserved this batch can collect it.',
  404: 'This batch could not be found. Refresh the list and try again.',
} as const

async function collectBatch(batch: BatchOutSchema) {
  const id = batch.id
  if (!canCollect(batch) || id == null || pendingCollections.has(id)) return

  pendingCollections.add(id)
  collectionError.value = ''

  try {
    const result = await postApiBatchesByBatchIdCollect({ path: { batch_id: id } })
    const status = result.response?.status

    if (result.response?.ok && result.data?.status === 'collected') {
      confirmedCollections.add(id)
      const currentBatch = batches.value.find((row) => row.id === id)
      if (currentBatch) currentBatch.status = 'collected'
    } else if (status === 403 || status === 409) {
      collectionError.value = status === 403
        ? collectionErrors[403]
        : result.error?.message || 'This batch is no longer reserved.'
      await loadBatches()
    } else if (status === 401 || status === 404) {
      collectionError.value = collectionErrors[status]
    } else if (status === undefined) {
      collectionError.value = 'Could not connect to the server. Please try again.'
    } else {
      collectionError.value = 'Could not collect this batch. Please try again.'
    }
  } finally {
    pendingCollections.delete(id)
  }
}

onMounted(loadBatches)
</script>

<template>
  <main class="available-batches">
    <h1>{{ list.title }}</h1>

    <p v-if="reservationConflict" role="alert">This batch is already reserved.</p>
    <p v-if="reservationError" role="alert">{{ reservationError }}</p>
    <p v-if="collectionError" role="alert">{{ collectionError }}</p>
    <p v-if="loading" role="status">Loading {{ list.title.toLowerCase() }}…</p>
    <div v-else-if="loadFailed">
      <p role="alert">Could not load {{ list.title.toLowerCase() }}.</p>
      <button type="button" @click="loadBatches">Try again</button>
    </div>
    <p v-else-if="batches.length === 0" role="status">{{ list.empty }}</p>
    <ul v-else class="batch-list">
      <li v-for="(batch, index) in batches" :key="batch.id ?? `row-${index}`" class="batch">
        <h2>{{ batch.title || 'Untitled batch' }}</h2>
        <p v-if="batch.category">{{ batch.category }}</p>
        <dl>
          <div v-if="batch.quantity_kg != null || props.list === 'donations'">
            <dt>Quantity</dt>
            <dd>{{ batch.quantity_kg == null ? 'Not specified' : `${batch.quantity_kg} kg` }}</dd>
          </div>
          <div v-if="batch.pickup_date || batch.pickup_address || (batch.pickup_start && batch.pickup_end)">
            <dt>Pickup</dt>
            <dd v-if="batch.pickup_date">
              <time :datetime="batch.pickup_date">{{ batch.pickup_date }}</time>
            </dd>
            <dd v-if="batch.pickup_start && batch.pickup_end">
              {{ batch.pickup_start.slice(0, 5) }}–{{ batch.pickup_end.slice(0, 5) }}
            </dd>
            <dd v-if="batch.pickup_address">{{ batch.pickup_address }}</dd>
          </div>
          <div v-if="batch.use_by_date || props.list === 'donations'">
            <dt>Use by</dt>
            <dd>
              <time v-if="batch.use_by_date" :datetime="batch.use_by_date">{{ batch.use_by_date }}</time>
              <template v-else>Not specified</template>
            </dd>
          </div>
          <div v-if="props.list === 'donations'">
            <dt>Status</dt>
            <dd>{{ statusLabels.get(batch.status ?? '') ?? 'Unknown' }}</dd>
          </div>
        </dl>
        <button
          v-if="canReserve(batch) && batch.id != null"
          type="button"
          :disabled="pendingReservations.has(batch.id)"
          @click="reserveBatch(batch)"
        >
          {{ pendingReservations.has(batch.id) ? 'Reserving…' : 'Reserve' }}
        </button>
        <p v-if="props.list === 'reservations' && (batch.status === 'reserved' || batch.status === 'collected')">
          Status: {{ batch.status === 'collected' ? 'Collected' : 'Reserved' }}
        </p>
        <button
          v-if="canCollect(batch) && batch.id != null"
          type="button"
          :disabled="pendingCollections.has(batch.id)"
          @click="collectBatch(batch)"
        >
          {{ pendingCollections.has(batch.id) ? 'Collecting…' : 'Collect' }}
        </button>
      </li>
    </ul>
  </main>
</template>

<style scoped>
.available-batches {
  min-width: 0;
  padding-block: 1.5rem;
}

h1 {
  margin-bottom: 1rem;
}

.batch-list {
  display: grid;
  gap: 0.75rem;
  padding: 0;
  list-style: none;
}

.batch {
  padding: 1rem;
  overflow-wrap: anywhere;
  border: 1px solid var(--color-border);
  border-radius: 0.5rem;
  background: var(--color-background-soft);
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
