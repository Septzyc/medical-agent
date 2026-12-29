const API = '/api'

export async function getHealth() {
  try {
    const resp = await fetch(`${API}/health`)
    if (!resp.ok) return null
    return await resp.json()
  } catch {
    return null
  }
}

/**
 * 流式问答。后端返回 SSE，事件类型：
 *   meta   -> { rewritten_query, sources, mode }
 *   action -> { id, to, to_name, subject, body } 待确认的邮件草稿
 *   delta  -> { text }
 *   done   -> { latency_ms }
 *   error  -> { text }
 */
export async function streamChat(payload, { onMeta, onDelta, onAction, onDone, onError }) {
  let resp
  try {
    resp = await fetch(`${API}/chat/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    })
  } catch (err) {
    onError?.(`无法连接后端，请确认 uvicorn 已启动：${err.message}`)
    return
  }

  if (!resp.ok) {
    const detail = await resp.text()
    onError?.(`请求失败 ${resp.status}：${detail.slice(0, 300)}`)
    return
  }

  const reader = resp.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })

    let idx
    while ((idx = buffer.indexOf('\n\n')) >= 0) {
      const raw = buffer.slice(0, idx)
      buffer = buffer.slice(idx + 2)

      const line = raw.split('\n').find((l) => l.startsWith('data:'))
      if (!line) continue

      let evt
      try {
        evt = JSON.parse(line.slice(5).trim())
      } catch {
        continue
      }

      if (evt.type === 'meta') onMeta?.(evt)
      else if (evt.type === 'action') onAction?.(evt)
      else if (evt.type === 'delta') onDelta?.(evt.text)
      else if (evt.type === 'done') onDone?.(evt)
      else if (evt.type === 'error') onError?.(evt.text)
    }
  }
}

/** 确认发送邮件草稿，返回 { ok, to, subject, message } */
export async function confirmMail(id) {
  const resp = await fetch(`${API}/mail/confirm`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id })
  })
  const data = await resp.json().catch(() => ({}))
  if (!resp.ok) throw new Error(data.detail || `发送失败 ${resp.status}`)
  return data
}