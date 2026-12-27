import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Article } from '../types'
import { api, fmtTime, scoreBg, STATIC_MODE } from '../api'

export function ScoreBadge({ score, label }: { score: number; label: string }) {
  return (
    <span className={`chip ${scoreBg(score)} font-bold text-white`} title={label}>
      {score}
    </span>
  )
}

export function ArticleCard({ article, onUpdate }: { article: Article; onUpdate?: (a: Article) => void }) {
  const nav = useNavigate()
  const [busy, setBusy] = useState(false)
  const [researching, setResearching] = useState(false)
  const [msg, setMsg] = useState('')

  const toggleBookmark = async () => {
    setBusy(true)
    try {
      const r = await api.bookmark(article.id)
      onUpdate?.({ ...article, bookmarked: r.bookmarked })
    } catch (e: any) { setMsg(e.message) }
    setBusy(false)
  }

  const startResearch = async () => {
    setResearching(true)
    setMsg('')
    try {
      const r = await api.startResearch(article.id)
      setMsg('研究任务已启动，可在 我的→深度研究 查看进度')
      setTimeout(() => nav('/research'), 1200)
    } catch (e: any) { setMsg(e.message) }
    setResearching(false)
  }

  return (
    <div className="card p-3">
      <Link to={`/article/${article.id}`} className="block">
        <div className="flex items-start gap-2">
          <div className="min-w-0 flex-1">
            <h3 className="text-[15px] font-semibold leading-snug break-words">{article.title}</h3>
            <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-slate-500 dark:text-slate-400">
              <span className="font-medium text-navy-500 dark:text-navy-200">{article.source_name}</span>
              <span>{article.published_at ? fmtTime(article.published_at) : '时间未确认'}</span>
              {article.date_status === 'UNKNOWN_DATE' && <span className="chip bg-warn/15 text-warn">日期未确认</span>}
              {article.language === 'en' && <span className="chip bg-slate-200 dark:bg-navy-700">EN</span>}
              {(article.event_count ?? 1) > 1 && <span className="chip bg-navy-100 text-navy-700 dark:bg-navy-700 dark:text-navy-200">{article.event_count}家媒体报道</span>}
            </div>
          </div>
          <ScoreBadge score={article.score} label={article.importance_label} />
        </div>
        {article.summary && (
          <p className="mt-2 line-clamp-3 text-[13px] leading-5 text-slate-600 dark:text-slate-300 break-words">{article.summary}</p>
        )}
        {article.content_status === 'CONTENT_UNAVAILABLE' && (
          <p className="mt-1 text-xs text-warn">正文不可用，仅存标题与来源</p>
        )}
        <div className="mt-2 flex flex-wrap gap-1">
          {article.category_names.slice(0, 3).map(c => (
            <span key={c} className="chip bg-navy-50 text-navy-600 dark:bg-navy-700 dark:text-navy-200">{c}</span>
          ))}
          {article.customers.slice(0, 3).map(c => (
            <span key={c} className="chip bg-ok/10 text-ok">{c}</span>
          ))}
          {article.di_opportunities.length > 0 && (
            <span className="chip bg-warn/10 text-warn">DI机会×{article.di_opportunities.length}</span>
          )}
        </div>
      </Link>
      <div className="mt-2.5 flex gap-2 border-t border-slate-100 pt-2.5 dark:border-navy-700">
        {article.url ? (
          <a href={article.url} target="_blank" rel="noopener noreferrer" className="btn-outline flex-1 !py-1.5 text-xs">查看原文</a>
        ) : (
          <span className="btn-outline flex-1 !py-1.5 text-xs opacity-50">无原文链接</span>
        )}
        {!STATIC_MODE && (
          <button onClick={startResearch} disabled={researching} className="btn-outline flex-1 !py-1.5 text-xs">
            {researching ? '启动中…' : '深度研究'}
          </button>
        )}
        {!STATIC_MODE && (
          <button onClick={toggleBookmark} disabled={busy}
            className={`btn-outline flex-1 !py-1.5 text-xs ${article.bookmarked ? '!border-warn !text-warn' : ''}`}>
            {article.bookmarked ? '已收藏' : '收藏'}
          </button>
        )}
      </div>
      {msg && <p className="mt-1.5 text-xs text-navy-500 dark:text-navy-200">{msg}</p>}
    </div>
  )
}

export function CategoryTabs({ value, onChange }: { value: string; onChange: (c: string) => void }) {
  const tabs = [
    { code: '', short: '全部' }, { code: 'EDRIVE', short: '电驱' }, { code: 'ICE', short: '传统动力' },
    { code: 'CV', short: '商用车' }, { code: 'CHASSIS', short: '线控底盘' }, { code: 'AXIAL', short: '轴向磁通' },
    { code: 'MFG', short: '制造工艺' }, { code: 'DIGITAL', short: '工业AI' }, { code: 'LOGISTICS', short: '智能物流' },
    { code: 'INVEST', short: '工厂投资' }
  ]
  return (
    <div className="-mx-3 overflow-x-auto px-3 py-2 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
      <div className="flex gap-1.5">
        {tabs.map(t => (
          <button key={t.code} onClick={() => onChange(t.code)}
            className={`tab-item ${value === t.code ? 'bg-navy-700 text-white dark:bg-navy-500' : 'bg-white text-slate-600 dark:bg-navy-800 dark:text-slate-300 border border-slate-200 dark:border-navy-700'}`}>
            {t.short}
          </button>
        ))}
      </div>
    </div>
  )
}

export function PageHeader({ title, back, right }: { title: string; back?: string; right?: React.ReactNode }) {
  const nav = useNavigate()
  return (
    <div className="sticky top-0 z-30 flex items-center gap-2 border-b border-slate-200 bg-white/95 px-3 py-2.5 backdrop-blur dark:border-navy-700 dark:bg-navy-800/95">
      {back !== undefined && (
        <button onClick={() => (back ? nav(back) : nav(-1))} className="p-1 -ml-1" aria-label="返回">
          <svg className="h-5 w-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M15 19l-7-7 7-7" />
          </svg>
        </button>
      )}
      <h1 className="min-w-0 flex-1 truncate text-base font-bold">{title}</h1>
      {right}
    </div>
  )
}

export function Empty({ text }: { text: string }) {
  return <div className="py-14 text-center text-sm text-slate-400">{text}</div>
}

export function Loading() {
  return <div className="py-14 text-center text-sm text-slate-400">加载中…</div>
}