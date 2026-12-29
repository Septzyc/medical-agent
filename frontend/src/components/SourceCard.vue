<script setup>
import { computed, ref } from 'vue'

const props = defineProps({
  source: { type: Object, required: true }
})

const open = ref(false)

const meta = computed(() => {
  const s = props.source
  const parts = []
  if (s.section) parts.push(s.section)
  if (s.page && s.page > 0) parts.push(`第 ${s.page} 页`)
  if (s.publish_date) parts.push(`发布 ${s.publish_date}`)
  return parts.join(' · ')
})

const pct = computed(() => {
  const v = Number(props.source.score) || 0
  return `${Math.round(Math.min(v, 1) * 100)}%`
})
</script>

<template>
  <div
    class="source"
    :data-id="source.id"
    :class="{ open, keyword: source.keyword_hit }"
    @click="open = !open"
  >
    <div class="source-top">
      <span class="source-idx">{{ source.id }}</span>
      <span class="source-title">{{ source.title }}</span>
      <span class="source-score">{{ pct }}</span>
    </div>

    <div v-if="meta" class="source-meta">{{ meta }}</div>

    <div class="source-bar">
      <i :style="{ width: pct }"></i>
    </div>

    <p v-if="open" class="source-snippet">{{ source.snippet }}</p>

    <span v-if="source.keyword_hit" class="source-tag">关键词命中</span>
  </div>
</template>