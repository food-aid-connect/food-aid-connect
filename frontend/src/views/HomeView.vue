<script setup lang="ts">
import TheWelcome from '../components/TheWelcome.vue'
import ImpactStats from '../components/ImpactStats.vue'
import { session } from '@/auth/session'

const { user } = session
</script>

<template>
  <main>
    <ImpactStats v-if="user" />
    <TheWelcome />
  </main>
</template>
