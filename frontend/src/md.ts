// 轻量Markdown渲染（无第三方依赖，先转义HTML再渲染，防注入）
function escapeHtml(s: string): string {
  return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
}

function inline(s: string): string {
  return s
    .replace(/\[([^\]]+)\]\((https?:[^)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>')
    .replace(/\[([^\]]+)\]\(\)/g, '<strong>$1</strong>')
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/(^|[^"(>])(https?:\/\/[^\s<)]+)/g, '$1<a href="$2" target="_blank" rel="noopener noreferrer">$2</a>')
}

export function renderMarkdown(md: string): string {
  const lines = escapeHtml(md).split('\n')
  const out: string[] = []
  let inUl = false, inOl = false
  const closeLists = () => {
    if (inUl) { out.push('</ul>'); inUl = false }
    if (inOl) { out.push('</ol>'); inOl = false }
  }
  for (const raw of lines) {
    const line = raw.trimEnd()
    if (/^###\s/.test(line)) { closeLists(); out.push(`<h3>${inline(line.slice(4))}</h3>`) }
    else if (/^##\s/.test(line)) { closeLists(); out.push(`<h2>${inline(line.slice(3))}</h2>`) }
    else if (/^#\s/.test(line)) { closeLists(); out.push(`<h1>${inline(line.slice(2))}</h1>`) }
    else if (/^---+$/.test(line)) { closeLists(); out.push('<hr/>') }
    else if (/^&gt;\s?/.test(line)) { closeLists(); out.push(`<blockquote>${inline(line.replace(/^&gt;\s?/, ''))}</blockquote>`) }
    else if (/^[-*]\s/.test(line)) {
      if (inOl) { out.push('</ol>'); inOl = false }
      if (!inUl) { out.push('<ul>'); inUl = true }
      out.push(`<li>${inline(line.slice(2))}</li>`)
    }
    else if (/^\d+\.\s/.test(line)) {
      if (inUl) { out.push('</ul>'); inUl = false }
      if (!inOl) { out.push('<ol>'); inOl = true }
      out.push(`<li>${inline(line.replace(/^\d+\.\s/, ''))}</li>`)
    }
    else if (line === '') { closeLists() }
    else { closeLists(); out.push(`<p>${inline(line)}</p>`) }
  }
  closeLists()
  return out.join('\n')
}