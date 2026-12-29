/**
 * 极简 Markdown 渲染。
 *
 * 为什么不装 marked / markdown-it：回答内容固定是「结论 + 小标题 + 列表 + 偶尔表格」，
 * 自己实现 100 行够用，还省掉一次 npm 安装和打包体积。
 *
 * 安全：先整体 HTML 转义，再做行内标记替换，所以模型输出里的 <script> 不会被执行。
 */

const ESC = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ESC[c])

/** 行内：代码 → 加粗 → 斜体 → 引用角标 [1] */
function inline(text) {
  let s = esc(text)
  s = s.replace(/`([^`]+)`/g, '<code>$1</code>')
  s = s.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
  s = s.replace(/(^|[^*])\*([^*\n]{1,60})\*(?!\*)/g, '$1<em>$2</em>')
  // [1] [2] → 可点击角标，点后跳到对应出处
  s = s.replace(/\[(\d{1,2})\]/g, (m, n) => `<span class="cite" data-cite="${n}">${n}</span>`)
  return s
}

const isTableRow = (l) => l.includes('|')
const isTableSep = (l) => /^\s*\|?[\s:|-]*-[\s:|-]*\|[\s:|-]*$/.test(l) && l.includes('-')

function cells(line) {
  return line
    .replace(/^\s*\|/, '')
    .replace(/\|\s*$/, '')
    .split('|')
    .map((c) => c.trim())
}

export function renderMarkdown(src) {
  if (!src) return ''
  const lines = String(src).replace(/\r\n/g, '\n').split('\n')
  const out = []
  let i = 0

  while (i < lines.length) {
    const line = lines[i]

    if (!line.trim()) {
      i++
      continue
    }

    // 代码块
    if (/^```/.test(line.trim())) {
      i++
      const buf = []
      while (i < lines.length && !/^```/.test(lines[i].trim())) buf.push(lines[i++])
      i++
      out.push(`<pre><code>${esc(buf.join('\n'))}</code></pre>`)
      continue
    }

    // 分隔线
    if (/^(-{3,}|\*{3,}|_{3,})$/.test(line.trim())) {
      out.push('<hr />')
      i++
      continue
    }

    // 标题
    const h = line.match(/^(#{1,4})\s+(.*)$/)
    if (h) {
      const lv = Math.min(h[1].length + 2, 6)
      out.push(`<h${lv}>${inline(h[2])}</h${lv}>`)
      i++
      continue
    }

    // 表格
    if (isTableRow(line) && i + 1 < lines.length && isTableSep(lines[i + 1])) {
      const head = cells(line)
      i += 2
      const rows = []
      while (i < lines.length && isTableRow(lines[i]) && lines[i].trim()) {
        rows.push(cells(lines[i]))
        i++
      }
      const thead = `<thead><tr>${head.map((c) => `<th>${inline(c)}</th>`).join('')}</tr></thead>`
      const tbody = `<tbody>${rows
        .map((r) => `<tr>${r.map((c) => `<td>${inline(c)}</td>`).join('')}</tr>`)
        .join('')}</tbody>`
      out.push(`<div class="table-wrap"><table>${thead}${tbody}</table></div>`)
      continue
    }

    // 引用
    if (/^>\s?/.test(line)) {
      const buf = []
      while (i < lines.length && /^>\s?/.test(lines[i])) buf.push(lines[i++].replace(/^>\s?/, ''))
      out.push(`<blockquote>${buf.map((b) => inline(b)).join('<br />')}</blockquote>`)
      continue
    }

    // 图片（图片生成工具返回的 ![](/images/xxx.png)）
    const img = line.match(/^!\[([^\]]*)\]\(([^)\s]+)\)\s*$/)
    if (img) {
      out.push(
        `<figure class="md-fig"><img src="${img[2]}" alt="${esc(img[1])}" loading="lazy" />` +
          (img[1] ? `<figcaption>${esc(img[1])}</figcaption>` : '') +
          '</figure>'
      )
      i++
      continue
    }

    // 无序列表
    if (/^\s*[-*•]\s+/.test(line)) {
      const items = []
      while (i < lines.length && /^\s*[-*•]\s+/.test(lines[i])) {
        items.push(lines[i++].replace(/^\s*[-*•]\s+/, ''))
      }
      out.push(`<ul>${items.map((t) => `<li>${inline(t)}</li>`).join('')}</ul>`)
      continue
    }

    // 有序列表
    if (/^\s*\d+[.、)]\s+/.test(line)) {
      const items = []
      while (i < lines.length && /^\s*\d+[.、)]\s+/.test(lines[i])) {
        items.push(lines[i++].replace(/^\s*\d+[.、)]\s+/, ''))
      }
      out.push(`<ol>${items.map((t) => `<li>${inline(t)}</li>`).join('')}</ol>`)
      continue
    }

    // 普通段落
    const buf = []
    while (
      i < lines.length &&
      lines[i].trim() &&
      !/^(#{1,4}\s|```|>\s?|\s*[-*•]\s+|\s*\d+[.、)]\s+|!\[)/.test(lines[i]) &&
      !(isTableRow(lines[i]) && i + 1 < lines.length && isTableSep(lines[i + 1]))
    ) {
      buf.push(lines[i++])
    }
    out.push(`<p>${buf.map((b) => inline(b)).join('<br />')}</p>`)
  }

  return out.join('\n')
}

/** 去掉 markdown 标记，用于侧边栏标题、复制等纯文本场景 */
export function toPlain(src) {
  return String(src || '')
    .replace(/[#>*`_]/g, '')
    .replace(/\[(\d+)\]/g, '')
    .replace(/\s+/g, ' ')
    .trim()
}