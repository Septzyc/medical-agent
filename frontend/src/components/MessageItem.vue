<script setup>
import { computed, nextTick, ref } from 'vue'
import SourceCard from './SourceCard.vue'
import MailCard from './MailCard.vue'
import { renderMarkdown } from '../utils/markdown'

const props = defineProps({
  message: { type: Object, required: true }
})

const root = ref(null)
const sourcesOpen = ref(true)

const isUser = computed(() => props.message.role === 'user')
const html = computed(() => renderMarkdown(props.message.content))
const sources = computed(() => props.message.sources || [])

const showRewritten = computed(() => {
  const m = props.message
  return m.role === 'assistant' && m.rewritten && m.asked && m.rewritten !== m.asked
})

/** 点正文里的 [1] 角标，滚到对应出处并闪一下 */
async function onAnswerClick(e) {
  const hit = e.target.closest('.cite')
  if (!hit) return
  const id = hit.dataset.cite
  sourcesOpen.value = true
  await nextTick()
  const card = root.value?.querySelector(`.source[data-id="${id}"]`)
  if (!card) return
  card.scrollIntoView({ behavior: 'smooth', block: 'center' })
  card.classList.add('flash')
  window.setTimeout(() => card.classList.remove('flash'), 1400)
}
</script>

<template>
  <div ref="root" class="msg" :class="{ user: isUser, assistant: !isUser }">
    <div class="avatar">{{ isUser ? '你' : '医' }}</div>

    <div class="msg-body">
      <!-- 用户 -->
      <div v-if="isUser" class="user-bubble">{{ message.content }}</div>

      <!-- 助手 -->
      <template v-else>
        <div v-if="message.streaming && !message.content" class="typing">
          <i></i><i></i><i></i>
          <span v-if="sources.length">已找到 {{ sources.length }} 段资料，正在生成回答…</span>
          <span v-else-if="message.mode === 'general'">知识库未收录，改用通用知识回答…</span>
          <span v-else-if="message.mode === 'mail'">正在整理邮件…</span>
          <span v-else>正在检索知识库…</span>
        </div>

        <template v-else>
          <div v-if="message.mode === 'general'" class="mode-tag">
            通用知识 · 未经知识库核对
          </div>
          <div v-if="message.content" class="answer">
            <div class="md" @click="onAnswerClick" v-html="html"></div>
            <span v-if="message.streaming" class="caret"></span>
          </div>
          <MailCard v-if="message.action" :action="message.action" />
        </template>

        <div v-if="sources.length" class="sources">
          <button class="sources-toggle" type="button" @click="sourcesOpen = !sourcesOpen">
            <span class="dot"></span>
            参考材料 {{ sources.length }} 段
            <span class="chev" :class="{ down: sourcesOpen }">›</span>
          </button>

          <transition name="fold">
            <div v-show="sourcesOpen" class="source-list">
              <SourceCard v-for="s in sources" :key="s.id" :source="s" />
            </div>
          </transition>
        </div>

        <div v-if="showRewritten || message.latency" class="msg-meta">
          <span v-if="showRewritten">检索词已归一：{{ message.rewritten }}</span>
          <span v-if="message.latency">{{ message.latency }} ms</span>
        </div>
      </template>
    </div>
  </div>
</template>