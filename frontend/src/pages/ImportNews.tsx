import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { api } from '../api'
import { PageHeader } from '../components/ArticleCard'
import { useOnline } from '../App'

export default function ImportNews() {
  const nav = useNavigate()
  const online = useOnline()
  const [params] = useSearchParams()
  const [mode, setMode] = useState<'url' | 'text'>('url')
  const [url, setUrl] = useState('')
  const [title, setTitle] = useState('')
  const [content, setContent] = useState('')
  const [sourceName, setSourceName] = useState('')
  const [author, setAuthor] = useState('')
  const [publishedAt, setPublishedAt] = useState('')
  const [tags, setTags] = useState('')
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState('')
  const [warn, setWarn] = useState('')

  // PWA Share Target / Web Share API 传入的参数（?url=&title=&text=）
  useEffect(() => {
    const sharedUrl = params.get('url') || ''
    const sharedText = params.get('text') || ''
    const sharedTitle = params.get('title') || ''
    const extract = (s: string) => s.match(/https?:\/\/[^\s]+/)?.[0] || ''
    const u = sharedUrl || extract(sharedText)
    if (u) { setUrl(u); setMode('url') }
    if (sharedTitle) setTitle(sharedTitle)
    if (sharedText && !u) { setContent(sharedText); setMode('text') }
  }, [params])

  const pasteFromClipboard = async () => {
    try {
      const text = await navigator.clipboard.readText()
      const u = text.match(/https?:\/\/[^\s]+/)?.[0]
      if (u) setUrl(u)
      else setMsg('剪贴板中没有链接，可直接粘贴正文')
    } catch { setMsg('无法读取剪贴板，请手动粘贴') }
  }

  const submit = async () => {
    setBusy(true); setMsg(''); setWarn('')
    try {
      const tagList = tags.split(/[,，\s]+/).filter(Boolean)
      if (mode === 'url') {
        if (!url.trim()) { setMsg('请粘贴文章URL'); setBusy(false); return }
        const r = await api.importUrl({ url: url.trim(), source_name: sourceName, tags: tagList, note })
        if (r.status === 'DUPLICATE') { setMsg('该文章已存在，即将打开'); setTimeout(() => nav(`/article/${r.article.id}`), 800) }
        else {
          if (r.warning) setWarn(r.warning)
          nav(`/article/${r.article.id}`)
        }
      } else {
        if (!title.trim()) { setMsg('请输入标题'); setBusy(false); return }
        const r = await api.importText({
          title: title.trim(), content, url, source_name: sourceName || '手动导入',
          author, published_at: publishedAt, tags: tagList, note
        })
        if (r.status === 'DUPLICATE') { setMsg('该文章已存在，即将打开'); setTimeout(() => nav(`/article/${r.article.id}`), 800) }
        else nav(`/article/${r.article.id}`)
      }
    } catch (e: any) { setMsg(e.message) }
    setBusy(false)
  }

  return (
    <div>
      <PageHeader title="导入新闻" back="" />
      <div className="space-y-3 px-3 pt-3">
        {!online && <p className="card p-2.5 text-xs text-warn">离线状态：URL导入需要网络。可先手动保存标题与正文。</p>}
        <div className="flex gap-2">
          <button onClick={() => setMode('url')} className={`btn flex-1 ${mode === 'url' ? 'btn-primary' : 'btn-outline'}`}>粘贴文章链接</button>
          <button onClick={() => setMode('text')} className={`btn flex-1 ${mode === 'text' ? 'btn-primary' : 'btn-outline'}`}>手动输入正文</button>
        </div>

        <div className="card space-y-2.5 p-3">
          {mode === 'url' ? (
            <>
              <label className="block text-xs font-medium text-slate-500">文章URL（支持公众号公开文章链接 mp.weixin.qq.com/s/…）</label>
              <div className="flex gap-2">
                <input value={url} onChange={e => setUrl(e.target.value)} className="input flex-1" placeholder="https://…" inputMode="url" />
                <button onClick={pasteFromClipboard} className="btn-outline text-xs">读取剪贴板</button>
              </div>
              <p className="text-[11px] leading-4 text-slate-400">
                系统将合法抓取公开页面：提取标题/作者/发布时间/正文。正文无法获取时保留标题与链接并标记CONTENT_UNAVAILABLE，不会编造内容。
              </p>
            </>
          ) : (
            <>
              <label className="block text-xs font-medium text-slate-500">标题 *</label>
              <input value={title} onChange={e => setTitle(e.target.value)} className="input" placeholder="新闻标题" />
              <label className="block text-xs font-medium text-slate-500">正文（可粘贴公众号/视频字幕文本）</label>
              <textarea value={content} onChange={e => setContent(e.target.value)} className="input min-h-[140px]" placeholder="粘贴文章正文或视频字幕…" />
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-xs font-medium text-slate-500">作者</label>
                  <input value={author} onChange={e => setAuthor(e.target.value)} className="input" />
                </div>
                <div>
                  <label className="block text-xs font-medium text-slate-500">发布时间（可空）</label>
                  <input value={publishedAt} onChange={e => setPublishedAt(e.target.value)} className="input" placeholder="2026-12-21T08:00" />
                </div>
              </div>
              <label className="block text-xs font-medium text-slate-500">原文链接（可空）</label>
              <input value={url} onChange={e => setUrl(e.target.value)} className="input" placeholder="https://…" inputMode="url" />
            </>
          )}
          <label className="block text-xs font-medium text-slate-500">来源名称（如：AI汽车制造业）</label>
          <input value={sourceName} onChange={e => setSourceName(e.target.value)} className="input" placeholder="留空则自动识别" />
          <label className="block text-xs font-medium text-slate-500">客户/标签（逗号分隔）</label>
          <input value={tags} onChange={e => setTags(e.target.value)} className="input" placeholder="玉柴, 电驱" />
          <label className="block text-xs font-medium text-slate-500">备注</label>
          <textarea value={note} onChange={e => setNote(e.target.value)} className="input min-h-[60px]" />
          <button onClick={submit} disabled={busy} className="btn-primary w-full">
            {busy ? '导入分析中…' : '导入并分析'}
          </button>
          {msg && <p className="text-xs text-warn">{msg}</p>}
          {warn && <p className="text-xs text-warn">{warn}</p>}
        </div>
        <p className="pb-2 text-[11px] leading-4 text-slate-400">
          提示：在支持的浏览器中，可将本应用添加到主屏幕后通过系统分享菜单直接分享文章链接到 AutoInsight（PWA Share Target）。iPhone Safari 请使用分享→复制链接后粘贴导入。
        </p>
      </div>
    </div>
  )
}