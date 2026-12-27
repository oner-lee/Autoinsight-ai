import { useCallback, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { Opportunity, STAGES } from '../types'
import { api, STATIC_MODE } from '../api'
import { Empty, Loading, PageHeader } from '../components/ArticleCard'

export default function Opportunities() {
  const nav = useNavigate()
  const [opps, setOpps] = useState<Opportunity[]>([])
  const [stage, setStage] = useState('')
  const [q, setQ] = useState('')
  const [loading, setLoading] = useState(true)
  const [msg, setMsg] = useState('')

  const load = useCallback(async () => {
    try {
      const all = await api.opportunities(STATIC_MODE ? {} : { stage, q })
      // 静态模式：全量快照在前端过滤
      setOpps(STATIC_MODE
        ? all.filter(o => (!stage || o.stage === stage) && (!q || o.name.toLowerCase().includes(q.toLowerCase()) || (o.customer || '').toLowerCase().includes(q.toLowerCase())))
        : all)
    } catch (e: any) { setMsg(e.message) }
    setLoading(false)
  }, [stage, q])
  useEffect(() => { load() }, [load])

  const changeStage = async (o: Opportunity, newStage: string) => {
    if (newStage === 'CONFIRMED_PROJECT' && !confirm('确认将该项目标记为「确认项目」？此操作记录为用户手动确认（非AI推断）。')) {
      load(); return
    }
    try {
      await api.updateOpportunity(o.id, { ...o, stage: newStage })
      load()
    } catch (e: any) { setMsg(e.message) }
  }

  const exportFile = (fmt: 'csv' | 'md') => {
    window.open(`/api/opportunities/export?format=${fmt}`, '_blank')
  }

  const stageInfo = (code: string) => STAGES.find(s => s.code === code) || STAGES[0]

  return (
    <div>
      <PageHeader title="机会追踪" right={STATIC_MODE ? undefined : (
        <Link to="/opportunities/new" className="btn-primary !py-1.5 text-xs">+ 新建</Link>
      )} />
      <div className="px-3 pt-2">
        <div className="flex gap-2 pb-2">
          <input className="input flex-1" placeholder="搜索机会…" value={q}
            onChange={e => setQ(e.target.value)} />
          {!STATIC_MODE && <button onClick={() => exportFile('csv')} className="btn-outline text-xs">CSV</button>}
          {!STATIC_MODE && <button onClick={() => exportFile('md')} className="btn-outline text-xs">MD</button>}
        </div>
        <div className="-mx-3 overflow-x-auto px-3 pb-2 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
          <div className="flex gap-1.5">
            <button onClick={() => setStage('')} className={`tab-item ${stage === '' ? 'bg-navy-700 text-white' : 'bg-white dark:bg-navy-800 border border-slate-200 dark:border-navy-700'}`}>全部</button>
            {STAGES.map(s => (
              <button key={s.code} onClick={() => setStage(s.code)}
                className={`tab-item ${stage === s.code ? 'bg-navy-700 text-white' : 'bg-white dark:bg-navy-800 border border-slate-200 dark:border-navy-700'}`}>
                {s.name}
              </button>
            ))}
          </div>
        </div>
        {msg && <p className="card mb-2 p-2 text-xs text-warn">{msg}</p>}
        {loading ? <Loading /> : opps.length === 0 ? <Empty text={STATIC_MODE ? '暂无机会卡片（静态展示版）' : '暂无机会卡片。新闻详情页可【转为机会】'} /> : (
          <div className="space-y-2.5">
            {opps.map(o => {
              const st = stageInfo(o.stage)
              return (
                <div key={o.id} className="card p-3">
                  <div className="flex items-start justify-between gap-2">
                    <p className="min-w-0 flex-1 text-sm font-semibold leading-snug break-words">{o.name}</p>
                    <span className={`chip ${st.color} text-white shrink-0`}>{st.name}</span>
                  </div>
                  <div className="mt-1.5 flex flex-wrap gap-x-2 gap-y-0.5 text-xs text-slate-500">
                    {o.customer && <span className="font-medium text-navy-500 dark:text-navy-200">{o.customer}</span>}
                    {o.factory && <span>{o.factory}</span>}
                    {o.process && <span>{o.process}</span>}
                    <span className={o.origin === 'USER_CONFIRMED' ? 'text-ok' : o.origin === 'AI_INFERENCE' ? 'text-warn' : ''}>
                      {o.origin === 'USER_CONFIRMED' ? '用户确认' : o.origin === 'AI_INFERENCE' ? 'AI推断' : '媒体新闻'}
                    </span>
                  </div>
                  {o.candidate_solutions.length > 0 && (
                    <div className="mt-1.5 flex flex-wrap gap-1">
                      {o.candidate_solutions.slice(0, 4).map(s => <span key={s} className="chip bg-navy-50 text-navy-600 dark:bg-navy-700 dark:text-navy-200">{s}</span>)}
                    </div>
                  )}
                  {o.suggested_action && <p className="mt-1.5 text-xs leading-5 text-slate-500 dark:text-slate-400">{o.suggested_action}</p>}
                  {o.next_followup_date && <p className="mt-1 text-[11px] text-warn">下次跟进：{o.next_followup_date}</p>}
                  {(o.evidence?.length ?? 0) > 0 && (
                    <div className="mt-1.5 space-y-0.5">
                      {o.evidence!.slice(0, 3).map(e => (
                        <p key={e.id} className="text-[11px] text-slate-400 break-words">
                          <span className={e.type === 'USER_CONFIRMED' ? 'text-ok' : e.type === 'AI_INFERENCE' ? 'text-warn' : ''}>
                            [{e.type === 'USER_CONFIRMED' ? '用户确认' : e.type === 'AI_INFERENCE' ? 'AI推断' : '媒体'}]
                          </span> {e.description}
                          {e.source_url && <a className="ml-1 text-navy-500 underline" href={e.source_url} target="_blank" rel="noopener noreferrer">来源</a>}
                        </p>
                      ))}
                    </div>
                  )}
                  {!STATIC_MODE && (
                    <div className="mt-2 flex items-center gap-2 border-t border-slate-100 pt-2 dark:border-navy-700">
                      <select value={o.stage} onChange={e => changeStage(o, e.target.value)}
                        className="input !w-auto flex-1 !py-1.5 text-xs">
                        {STAGES.map(s => <option key={s.code} value={s.code}>{s.name}</option>)}
                      </select>
                      <button onClick={() => nav(`/opportunities/${o.id}/edit`, { state: { opp: o } })} className="btn-outline !py-1.5 text-xs">编辑</button>
                      <button onClick={async () => { await api.bookmarkOpportunity(o.id); load() }}
                        className={`btn-outline !py-1.5 text-xs ${o.bookmarked ? '!text-warn !border-warn' : ''}`}>
                        {o.bookmarked ? '★' : '☆'}
                      </button>
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        )}
      </div>
    </div>
  )
}