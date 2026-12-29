<script setup>
import { onMounted, ref } from 'vue'
import ChatWindow from './components/ChatWindow.vue'
import { getHealth } from './api'

const health = ref(null)

onMounted(async () => {
  health.value = await getHealth()
})
</script>

<template>
  <ChatWindow :health="health" />
</template>