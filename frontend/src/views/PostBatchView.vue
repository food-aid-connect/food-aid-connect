<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { postApiBatches } from '@/api/generated'
import { authFormErrors } from '@/auth/form-errors'

const router = useRouter()
const submitting = ref(false)
const errors = ref<string[]>([])

const title = ref('')
const quantityKg = ref(1)
const pickupDate = ref('')
const useByDate = ref('')
const pickupAddress = ref('')
const pickupStart = ref('')
const pickupEnd = ref('')
const QUANTITIES  = [0.25, 0.5, 1, 2, 5, 10, 20, 50]
const CATEGORIES = ['Bread and bakery', 'Fruit and vegetables', 'Canned and dry goods', 'Dairy', 'Prepared meals', 'Other'] as const
const category = ref<(typeof CATEGORIES)[number] | ''>('')

async function submit() {
  if (submitting.value) return

  errors.value = []
  submitting.value = true

  const body = {
    title: title.value,
    quantity_kg: quantityKg.value,
    pickup_date: pickupDate.value,
    use_by_date: useByDate.value,
    category: category.value || undefined,
    pickup_address: pickupAddress.value || undefined,
    pickup_start: pickupStart.value || undefined,
    pickup_end: pickupEnd.value || undefined,
  }

  try {
    const result = await postApiBatches({ body })
    if (result.error || !result.data) {
      errors.value = authFormErrors(
        result.error,
        result.response?.status,
        'Could not post your batch. Please try again.',
      )
      return
    }
    await router.push({ name: 'my-batches' })
  } finally {
    submitting.value = false
  }
}

</script>

<template>
  <main class="post-batch">
    <h1>Post a batch</h1>
    <form @submit.prevent="submit">
      <label>
        Title
        <input type="text" v-model="title" required>
      </label>
      <label>
        Quantity
        <select v-model.number="quantityKg">
            <option v-for="q in QUANTITIES" :key="q" :value="q">{{ q }} kg</option>
        </select>
      </label>
      <label>
        Pickup date
        <input type="date" v-model="pickupDate" required>
      </label>
      <label>
        Use-by date
        <input type="date" v-model="useByDate" required>
      </label>
      <label>
        Category
        <select v-model="category">
          <option value="">No category</option>
          <option v-for="c in CATEGORIES" :key="c" :value="c">{{ c }} </option>
        </select>
      </label>
      <label>
        Pickup address
        <input type="text" v-model="pickupAddress">
      </label>
      <label>
        Pickup start
        <input type="time" v-model="pickupStart">		
      </label>
      <label>
        Pickup end
        <input type="time" v-model="pickupEnd">		
      </label>
      <button :disabled="submitting" type="submit">{{ submitting ? 'Posting…' : 'Post batch' }}</button>
      <div v-if="errors.length" role="alert">
        <p v-for="(error, index) in errors" :key="index">{{ error }}</p>
      </div>
    </form>  
  </main>
</template>

<style scoped>
.post-batch form {
  display: flex;
  flex-direction: column;
  gap: 1rem;
  max-width: 30rem;
}

.post-batch label {
  display: flex;
  flex-direction: column;
  gap: 0.25rem;
}

.post-batch input,
.post-batch select {
  padding: 0.4rem;
  box-sizing: border-box;
}

.post-batch button {
  align-self: flex-start;
}
</style>