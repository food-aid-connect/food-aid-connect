<script setup lang="ts">
import ImpactStats from '../components/ImpactStats.vue'
import { session } from '@/auth/session'

const { user } = session
</script>

<template>
  <main>
    <h1>Food-aid Connect</h1>
    <p>Donors share their surplus food and charities reserve and collect it.</p>
    <ImpactStats v-if="user" />
  </main>
</template>
