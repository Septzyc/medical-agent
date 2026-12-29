<script setup>
import { computed, nextTick, ref, onMounted } from 'vue'
import MessageItem from './MessageItem.vue'
import { streamChat } from '../api'
import { toPlain } from '../utils/markdown'

const props = defineProps({
  health: { type: Object, default: null }
})

/* ---------- 会话：只存在内存里，刷新即清空 ---------- */
let sessionSeq = 0
let msgSeq = 0

const sessions = ref([])
const currentId = ref(null)
const input = ref('')
const loading = ref(false)
const scroller = ref(null)
const inputEl = ref(null)

const current = computed(() => sessions.value.find((s) => s.id === currentId.value) || null)
const messages = computed(() => (current.value ? current.value.messages : []))
const history = computed(() =>
  messages.value.filter((m) => !m.streaming && m.content).slice(-6)
)

const examples = [
  '孩子发烧 39 度，能吃布洛芬吗',
  '高血压每天吃多少盐',
  '尿酸高不能吃什么',
  '感冒了要不要吃阿莫西林',
  '他汀应该什么时候吃',
  '缺铁性贫血吃什么补得快'
]

function newSession() {
  if (loading.value) return
  const s = { id: ++sessionSeq, title: '新对话', messages: [], at: Date.now() }
  sessions.value.unshift(s)
  currentId.value = s.id
  input.value = ''
  nextTick(() => {
    inputEl.value?.focus()
    autoGrow()
  })
}

function switchSession(id) {
  if (loading.value || id === currentId.value) return
  currentId.value = id
  nextTick(scrollToBottom)
}

function clearSession() {
  if (loading.value || !current.value) return
  current.value.messages = []
  current.value.title = '新对话'
}

onMounted(newSession)

/* ---------- 状态 ---------- */
const shortModel = (m) => (m ? String(m).split('/').pop() : '—')

const llmName = computed(() => shortModel(props.health?.llm_model))
const embedName = computed(() => shortModel(props.health?.embed_model))
const storeName = computed(() =>
  props.health?.store_backend === 'chroma' ? 'Chroma' : '本地 numpy'
)

const statusText = computed(() => {
  const h = props.health
  if (!h) return '后端未连接'
  if (!h.llm_configured) return '未配置模型 Key'
  if (!h.chunks) return '知识库为空'
  return '运行正常'
})

const statusCls = computed(() => {
  const h = props.health
  return h && h.llm_configured && h.chunks > 0 ? 'ok' : 'warn'
})

/* ---------- 滚动 ---------- */
function nearBottom() {
  const el = scroller.value
  if (!el) return true
  return el.scrollHeight - el.scrollTop - el.clientHeight < 160
}

async function scrollToBottom(force = false) {
  await nextTick()
  const el = scroller.value
  if (!el) return
  if (force || nearBottom()) el.scrollTop = el.scrollHeight
}

/* ---------- 输入框自适应高度 ---------- */
function autoGrow() {
  const el = inputEl.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = `${Math.min(el.scrollHeight, 140)}px`
}

function askExample(q) {
  input.value = q
  nextTick(() => {
    autoGrow()
    send()
  })
}

/* ---------- 发送 ---------- */
async function send() {
  const question = input.value.trim()
  if (!question || loading.value || !current.value) return

  const session = current.value
  const hist = history.value.map((m) => ({ role: m.role, content: m.content }))

  input.value = ''
  nextTick(autoGrow)

  if (!session.messages.length) session.title = toPlain(question).slice(0, 18)

  session.messages.push({ key: ++msgSeq, role: 'user', content: question })
  session.messages.push({
    key: ++msgSeq,
    role: 'assistant',
    content: '',
    sources: [],
    rewritten: '',
    mode: '',
    action: null,
    latency: 0,
    streaming: true,
    asked: question
  })
  // 必须拿到数组里的响应式代理再改，直接改 push 进去的原始对象界面不会更新
  const reply = session.messages[session.messages.length - 1]

  loading.value = true
  scrollToBottom(true)

  await streamChat(
    { messages: hist, question },
    {
      onMeta(meta) {
        reply.rewritten = meta.rewritten_query || ''
        reply.mode = meta.mode || 'kb'
        reply.sources = meta.sources || []
        scrollToBottom()
      },
      onDelta(text) {
        reply.content += text
        scrollToBottom()
      },
      onAction(action) {
        reply.mode = 'mail'
        reply.action = { ...action, status: 'pending' }
        scrollToBottom()
      },
      onDone(info) {
        reply.latency = info.latency_ms || 0
      },
      onError(err) {
        reply.content += (reply.content ? '\n\n' : '') + `**出错了**：${err}`
      }
    }
  )

  reply.streaming = false
  if (!reply.content && !reply.action) reply.content = '（没有返回内容）'
  loading.value = false
  scrollToBottom()
}
</script>

<template>
  <div class="shell">
    <!-- 左栏 -->
    <aside class="side">
      <div class="brand">
        <div class="logo">医</div>
        <div class="brand-text">
          <strong>医问</strong>
          <span>本地医学知识库 · RAG</span>
        </div>
      </div>

      <button class="new-btn" type="button" :disabled="loading" @click="newSession">
        <svg viewBox="0 0 24 24" width="15" height="15" aria-hidden="true">
          <path d="M12 5v14M5 12h14" stroke="currentColor" stroke-width="2" stroke-linecap="round" />
        </svg>
        新对话
      </button>

      <div class="side-label">会话</div>
      <div class="session-list">
        <button
          v-for="s in sessions"
          :key="s.id"
          type="button"
          class="session"
          :class="{ active: s.id === currentId }"
          @click="switchSession(s.id)"
        >
          <span class="s-title">{{ s.title }}</span>
          <span class="s-meta">{{ s.messages.length ? Math.ceil(s.messages.length / 2) + ' 轮' : '空' }}</span>
        </button>
      </div>

      <div class="kb">
        <div class="kb-head">知识库</div>
        <div class="kb-num">
          {{ health?.chunks ?? '—' }}<small>段已索引</small>
        </div>
        <div class="kb-row"><span>向量</span><b>{{ embedName }}</b></div>
        <div class="kb-row"><span>生成</span><b>{{ llmName }}</b></div>
        <div class="kb-row"><span>存储</span><b>{{ storeName }}</b></div>
      </div>

      <p class="side-foot">会话只留在当前页面，刷新即清空</p>
    </aside>

    <!-- 右栏 -->
    <main class="main">
      <header class="topbar">
        <div class="topbar-title">
          <h1>{{ current?.title || '新对话' }}</h1>
          <span>{{ messages.length }} 条消息 · 不落盘</span>
        </div>
        <div class="topbar-actions">
          <span class="chip" :class="statusCls"><i></i>{{ statusText }}</span>
          <button
            class="ghost-btn"
            type="button"
            :disabled="loading || !messages.length"
            @click="clearSession"
          >
            清空
          </button>
        </div>
      </header>

      <section ref="scroller" class="messages">
        <div v-if="!messages.length" class="empty">
          <div class="empty-mark">医</div>
          <h2>今天想了解什么？</h2>
          <p>已索引 {{ health?.chunks ?? 0 }} 段本地医学资料，回答会标注出处，查不到会说查不到</p>
          <div class="examples">
            <button v-for="q in examples" :key="q" type="button" @click="askExample(q)">
              {{ q }}
            </button>
          </div>
        </div>

        <MessageItem v-for="m in messages" :key="m.key" :message="m" />
      </section>

      <form class="composer" @submit.prevent="send">
        <div class="input-wrap" :class="{ busy: loading }">
          <textarea
            ref="inputEl"
            v-model="input"
            rows="1"
            placeholder="问点具体的，比如「二甲双胍怎么吃」"
            @input="autoGrow"
            @keydown.enter.exact.prevent="send"
          ></textarea>
          <button class="send" type="submit" :disabled="loading || !input.trim()" aria-label="发送">
            <svg viewBox="0 0 24 24" width="17" height="17" aria-hidden="true">
              <path d="M4 12l16-8-6 8 6 8-16-8z" fill="currentColor" />
            </svg>
          </button>
        </div>
        <div class="composer-hint">
          Enter 发送 · Shift + Enter 换行 · 输出不构成医疗建议
        </div>
      </form>
    </main>
  </div>
</template>