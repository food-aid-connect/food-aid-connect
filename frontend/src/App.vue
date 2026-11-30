<script setup lang="ts">
import { ref } from 'vue'
import { RouterLink, RouterView, useRouter } from 'vue-router'
import { session } from '@/auth/session'

const { user, restoreFailed } = session
const router = useRouter()
const loggingOut = ref(false)
const logoutFailed = ref(false)

async function logout() {
  if (loggingOut.value) return
  loggingOut.value = true
  logoutFailed.value = false

  try {
    if (await session.logout()) {
      await router.replace({ name: 'login' })
    } else {
      logoutFailed.value = true
    }
  } finally {
    loggingOut.value = false
  }
}
</script>

<template>
  <header class="site-header">
  <RouterLink to="/" class="brand">
    <img src="@/assets/logo.svg" alt="Food-aid Connect, home" width="109" height="80" />
  </RouterLink>

  <nav aria-label="Main navigation">
    <RouterLink to="/">Home</RouterLink>
    <template v-if="user?.role === 'donor'">
      <RouterLink :to="{ name: 'my-batches' }">My donated batches</RouterLink>
      <RouterLink :to="{ name: 'post-batch' }">Post a batch</RouterLink>
    </template>
    <template v-if="user?.role === 'charity'">
      <RouterLink :to="{ name: 'available-batches' }">Available batches</RouterLink>
      <RouterLink :to="{ name: 'my-reservations' }">My reservations</RouterLink>
    </template>
    <button v-if="user" type="button" :disabled="loggingOut" @click="logout">
      {{ loggingOut ? 'Logging out…' : 'Log out' }}
    </button>
    <template v-else>
      <RouterLink :to="{ name: 'login' }">Log in</RouterLink>
      <RouterLink :to="{ name: 'register' }">Register</RouterLink>
    </template>
  </nav>
</header>

<p v-if="user" class="session-info">{{ user.email }} ({{ user.role }})</p>
<p v-if="restoreFailed" role="alert">Could not check your session. Refresh the page to try again.</p>
<p v-if="logoutFailed" role="alert">Could not log out. Please try again.</p>

  <RouterView v-slot="{ Component, route }">
    <component :is="Component" :key="route.path" />
  </RouterView>
</template>

<style scoped>
.site-header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space);
  padding-bottom: var(--space);
  margin-bottom: var(--space);
  border-bottom: 1px solid var(--color-border);
}

.brand {
  display: flex;
}

.brand img {
  display: block;
  max-width: 100%;
  height: auto;
}

nav {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem 1rem;
}

nav a {
  padding: 0.25rem 0.5rem;
  border-radius: var(--radius);
}

nav a.router-link-exact-active {
  font-weight: 600;
  border-bottom: 2px solid var(--color-primary);
}

.session-info {
  margin-bottom: var(--space);
  font-size: 0.9rem;
}

/* On a phone, a smaller logo leaves room for the menu */
@media (max-width: 600px) {
  .brand img {
    width: 82px;
  }
}
</style>
