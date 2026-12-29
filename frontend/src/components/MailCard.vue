<script setup>
import { computed, ref } from 'vue'
import { confirmMail } from '../api'

const props = defineProps({
  action: { type: Object, required: true }
})

const state = ref(props.action.status || 'pending') // pending | sending | sent | failed
const note = ref('')
const open = ref(false)

const recipient = computed(() =>
  props.action.to_name ? `${props.action.to_name} <${props.action.to}>` : props.action.to
)

async function submit() {
  if (state.value === 'sending' || state.value === 'sent') return
  state.value = 'sending'
  try {
    const r = await confirmMail(props.action.id)
    state.value = 'sent'
    note.value = r.message || `已发送至 ${r.to}`
  } catch (err) {
    state.value = 'failed'
    note.value = err.message
  }
}
</script>

<template>
  <div class="mail-card" :class="state">
    <div class="mail-head">
      <span class="mail-tag">{{ state === 'sent' ? '已发送' : '待确认发送' }}</span>
      <span class="mail-to">{{ recipient }}</span>
    </div>

    <div class="mail-subject">{{ action.subject }}</div>
    <div v-if="action.attach" class="mail-attach">附件：{{ action.attach }}</div>

    <div class="mail-body" :class="{ open }">{{ action.body }}</div>
    <button class="mail-more" type="button" @click="open = !open">
      {{ open ? '收起正文' : '展开正文' }}
    </button>

    <div class="mail-foot">
      <span v-if="note" class="mail-note" :class="state">{{ note }}</span>
      <button
        v-if="state !== 'sent'"
        class="mail-send"
        type="button"
        :disabled="state === 'sending'"
        @click="submit"
      >
        {{ state === 'sending' ? '发送中…' : state === 'failed' ? '重试发送' : '确认发送' }}
      </button>
      <span v-else class="mail-done">这封邮件由智能体通过 SMTP 发出</span>
    </div>
  </div>
</template>