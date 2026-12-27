import { useCallback, useEffect, useState } from 'react'
import { Source, CollectionJob } from '../types'
import { api, fmtTime, STATIC_MODE } from '../api'
import { Empty, Loading, PageHeader } from '../components/ArticleCard'

const STATUS_LABEL: Record<string, { text: string; cls: string }> = {
  OK: { text: '正常', cls: 'bg-ok/10 text-ok' },
  FAILED: { text: '采集失败', cls: 'bg-risk/10 text-risk' },
  UNVERIFIED: { text: '未验证', cls: 'bg-slate-200 text-slate-600 dark:bg-navy-700 dark:text-slate-300' },
  NEEDS_USER_LINK: { text: '需提供文章链接', cls: 'bg-warn/10 text-warn' },
  UNSUPPORTED: { text: '不支持自动采集', cls: 'bg-warn/10 text-warn' }
}

const EMPTY_FORM = {
  source_name: '', source_type: 'RSS', feed_url: '', homepage_url: '', account_id: '',
  category: '', priority: 3, enabled: true, collection_method: 'RSS', language: 'zh', notes: ''
}

export default function Sources() {
  const [sources, setSources] = useState<Source[]>([])
  const [jobs, setJobs] = useState<CollectionJob[]>([])
  const [loading, setLoading] = useState(true)
  const [tab, setTab] = useState<'sources' | 'jobs'>('sources')
  const [editing, setEditing] = useState<any | null>(null)
  const [msg, setMsg] = useState('')
  const [busyId, setBusyId] = useState<number | null>(null)
  const [hours, setHours] = useState(24)

  const load = useCallback(async () => {
    try {
      const [s, j] = await Promise.all([api.sources(), api.jobs()])
      setSources(s); setJobs(j)
    } catch (e: any) { setMsg(e.message) }
    setLoading(false)
  }, [])
  useEffect(() => { load() }, [load])

  const collectOne = async (s: Source) => {
    setBusyId(s.id); setMsg('')
    try {
      const j = await api.collectSource(s.id, hours)
      setMsg(`${s.source_name}: ${j.status} 新增${j.new} 去重${j.duplicates} 失败${j.failed}${j.error ? ' · ' + j.error : ''}`)
      load()
    } catch (e: any) { setMsg(e.message) }
    setBusyId(null)
  }

  const collectAll = async () => {
    setMsg('')
    try {
      await api.collectAll(hours)
      setMsg(`全部来源采集已后台启动（${hours}小时窗口），稍后刷新采集日志`)
      setTimeout(load, 45000)
    } catch (e: any) { setMsg(e.message) }
  }

  const save = async () => {
    try {
      if (editing.id) await api.updateSource(editing.id, editing)
      else await api.createSource(editing)
      setEditing(null); load()
    } catch (e: any) { setMsg(e.message) }
  }

  const remove = async (s: Source) => {
    if (!confirm(`删除来源「${s.source_name}」？已采集新闻不受影响`)) return
    await api.deleteSource(s.id)
    load()
  }

  const toggle = async (s: Source) => {
    await api.updateSource(s.id, { ...s, enabled: !s.enabled })
    load()
  }

  return (
    <div>
      <PageHeader title="来源管理" back="/profile" right={STATIC_MODE ? undefined : (
        <button onClick={() => setEditing({ ...EMPTY_FORM })} className="btn-primary !py-1.5 text-xs">+ 新增</button>
      )} />
      <div className="px-3 pt-2">
        <div className="flex gap-2 pb-2">
          <button onClick={() => setTab('sources')} className={`btn flex-1 text-xs ${tab === 'sources' ? 'btn-primary' : 'btn-outline'}`}>新闻来源 ({sources.length})</button>
          <button onClick={() => { setTab('jobs'); load() }} className={`btn flex-1 text-xs ${tab === 'jobs' ? 'btn-primary' : 'btn-outline'}`}>采集日志</button>
        </div>

        {tab === 'sources' && (
          <>
            {!STATIC_MODE && (
              <div className="flex items-center gap-2 pb-2 text-xs">
                <span className="text-slate-500">采集窗口</span>
                <select value={hours} onChange={e => setHours(Number(e.target.value))} className="input !w-auto !py-1.5">
                  <option value={24}>过去24小时</option>
                  <option value={72}>过去3天</option>
                  <option value={168}>过去7天</option>
                  <option value={720}>过去30天</option>
                </select>
                <button onClick={collectAll} className="btn-primary !py-1.5 text-xs">全部更新</button>
              </div>
            )}
            {STATIC_MODE && <p className="pb-2 text-xs text-slate-500">静态展示版：新闻由云端定时任务每日自动采集更新</p>}
            {msg && <p className="card mb-2 p-2 text-xs text-navy-600 dark:text-navy-200 break-words">{msg}</p>}
            {loading ? <Loading /> : (
              <div className="space-y-2">
                {sources.map(s => {
                  const st = STATUS_LABEL[s.access_status] || STATUS_LABEL.UNVERIFIED
                  return (
                    <div key={s.id} className="card p-3">
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="text-sm font-semibold break-words">{s.source_name}
                            <span className="ml-1.5 text-[10px] font-normal text-slate-400">{s.source_type} · {s.language.toUpperCase()}</span>
                          </p>
                          <div className="mt-1 flex flex-wrap gap-1">
                            <span className={`chip ${st.cls}`}>{st.text}</span>
                            <span className="chip bg-slate-100 dark:bg-navy-700">{s.collection_method}</span>
                            {!s.enabled && <span className="chip bg-slate-200 text-slate-500 dark:bg-navy-700">已停用</span>}
                          </div>
                        </div>
                        {!STATIC_MODE && (
                          <button onClick={() => toggle(s)} className={`text-xs ${s.enabled ? 'text-ok' : 'text-slate-400'}`}>
                            {s.enabled ? '启用中' : '已停用'}
                          </button>
                        )}
                      </div>
                      {s.notes && <p className="mt-1.5 text-[11px] leading-4 text-slate-500 dark:text-slate-400">{s.notes}</p>}
                      <p className="mt-1 text-[11px] text-slate-400">
                        {s.last_success_at ? `最近成功 ${fmtTime(s.last_success_at)}` : '尚未成功采集'}
                      </p>
                      {!STATIC_MODE && (
                        <div className="mt-2 flex gap-2">
                          <button onClick={() => collectOne(s)} disabled={busyId === s.id} className="btn-outline flex-1 !py-1.5 text-xs">
                            {busyId === s.id ? '采集中…' : '单独更新'}
                          </button>
                          <button onClick={() => setEditing({ ...s })} className="btn-outline flex-1 !py-1.5 text-xs">编辑</button>
                          <button onClick={() => remove(s)} className="btn-outline flex-1 !py-1.5 text-xs !text-risk">删除</button>
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>
            )}
          </>
        )}

        {tab === 'jobs' && (
          <div className="space-y-2">
            {jobs.length === 0 && <Empty text="暂无采集记录" />}
            {jobs.map(j => (
              <div key={j.id} className="card p-3 text-xs">
                <div className="flex justify-between">
                  <span className="font-semibold">{j.source_name}</span>
                  <span className={j.status === 'SUCCESS' ? 'text-ok' : j.status === 'FAILED' ? 'text-risk' : j.status === 'RUNNING' ? 'text-navy-500' : 'text-warn'}>
                    {j.status}{j.trigger === 'SCHEDULED' ? ' · 定时' : ''}
                  </span>
                </div>
                <p className="mt-1 text-slate-500">{fmtTime(j.started_at)} · 窗口{j.window_hours}h · 获取{j.fetched} 新增{j.new} 去重{j.duplicates} 失败{j.failed}</p>
                {j.error && <p className="mt-1 text-warn break-words">{j.error}</p>}
              </div>
            ))}
          </div>
        )}
      </div>

      {editing && (
        <div className="fixed inset-0 z-50 flex items-end bg-black/40 sm:items-center sm:justify-center" onClick={() => setEditing(null)}>
          <div className="safe-bottom max-h-[85vh] w-full max-w-lg overflow-y-auto rounded-t-2xl bg-white p-4 dark:bg-navy-800 sm:rounded-2xl" onClick={e => e.stopPropagation()}>
            <h2 className="text-base font-bold">{editing.id ? '编辑来源' : '新增来源'}</h2>
            <div className="mt-3 space-y-2.5">
              <input className="input" placeholder="来源名称 *" value={editing.source_name} onChange={e => setEditing({ ...editing, source_name: e.target.value })} />
              <div className="grid grid-cols-2 gap-2">
                <select className="input" value={editing.source_type} onChange={e => setEditing({ ...editing, source_type: e.target.value })}>
                  {['RSS', 'NEWS_SITE', 'WECHAT_MP', 'WECHAT_VIDEO', 'COMPANY_SITE', 'ASSOCIATION', 'TENDER', 'MANUAL_URL'].map(t => <option key={t}>{t}</option>)}
                </select>
                <select className="input" value={editing.collection_method} onChange={e => setEditing({ ...editing, collection_method: e.target.value })}>
                  {['RSS', 'PUBLIC_WEB', 'SEARCH_API', 'OFFICIAL_API', 'MANUAL_URL', 'MANUAL_TEXT', 'MANUAL_TRANSCRIPT'].map(t => <option key={t}>{t}</option>)}
                </select>
              </div>
              <input className="input" placeholder="Feed URL（RSS必填）" value={editing.feed_url} onChange={e => setEditing({ ...editing, feed_url: e.target.value })} />
              <input className="input" placeholder="主页URL" value={editing.homepage_url} onChange={e => setEditing({ ...editing, homepage_url: e.target.value })} />
              <input className="input" placeholder="公众号账号ID（未验证可留空）" value={editing.account_id} onChange={e => setEditing({ ...editing, account_id: e.target.value })} />
              <div className="grid grid-cols-2 gap-2">
                <select className="input" value={editing.language} onChange={e => setEditing({ ...editing, language: e.target.value })}>
                  <option value="zh">中文</option><option value="en">英文</option>
                </select>
                <select className="input" value={editing.priority} onChange={e => setEditing({ ...editing, priority: Number(e.target.value) })}>
                  {[1, 2, 3, 4, 5].map(p => <option key={p} value={p}>优先级 {p}</option>)}
                </select>
              </div>
              <textarea className="input min-h-[60px]" placeholder="备注" value={editing.notes} onChange={e => setEditing({ ...editing, notes: e.target.value })} />
              <div className="flex gap-2">
                <button onClick={() => setEditing(null)} className="btn-outline flex-1">取消</button>
                <button onClick={save} className="btn-primary flex-1">保存</button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}