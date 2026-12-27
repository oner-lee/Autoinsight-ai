import { useCallback, useEffect, useState } from 'react'
import { api, todayShanghai, STATIC_MODE } from '../api'
import { Empty, Loading, PageHeader } from '../components/ArticleCard'
import { renderMarkdown } from '../md'

export default function Briefings() {
  const [list, setList] = useState<any[]>([])
  const [current, setCurrent] = useState<any | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState('')

  const load = useCallback(async () => {
    try {
      const bs = await api.briefings()
      setList(bs)
      if (bs.length > 0) {
        setCurrent(await api.briefing(bs[0].date))
      }
    } catch (e: any) { setMsg(e.message) }
    setLoading(false)
  }, [])
  useEffect(() => { load() }, [load])

  const generate = async () => {
    setBusy(true); setMsg('')
    try {
      const b = await api.generateBriefing()
      setCurrent(b)
      setList(await api.briefings())
    } catch (e: any) { setMsg(e.message) }
    setBusy(false)
  }

  const select = async (date: string) => {
    setCurrent(await api.briefing(date))
  }

  const copy = async () => {
    if (!current) return
    try {
      await navigator.clipboard.writeText(current.markdown)
      setMsg('简报已复制到剪贴板')
    } catch { setMsg('复制失败，请使用导出Markdown') }
  }

  const exportMd = () => {
    if (!current) return
    const blob = new Blob([current.markdown], { type: 'text/markdown;charset=utf-8' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `AutoInsight简报_${current.date}.md`
    a.click()
    URL.revokeObjectURL(a.href)
  }

  return (
    <div>
      <PageHeader title="每日情报简报" back="/" right={STATIC_MODE ? undefined : (
        <button onClick={generate} disabled={busy} className="btn-primary !py-1.5 text-xs">
          {busy ? '生成中…' : '生成今日'}
        </button>
      )} />
      <div className="px-3 pt-2">
        {list.length > 0 && (
          <div className="-mx-3 overflow-x-auto px-3 pb-2 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
            <div className="flex gap-1.5">
              {list.map(b => (
                <button key={b.date} onClick={() => select(b.date)}
                  className={`tab-item ${current?.date === b.date ? 'bg-navy-700 text-white' : 'bg-white dark:bg-navy-800 border border-slate-200 dark:border-navy-700'}`}>
                  {b.date}
                </button>
              ))}
            </div>
          </div>
        )}
        {msg && <p className="card mb-2 p-2 text-xs text-navy-600 dark:text-navy-200">{msg}</p>}
        {loading ? <Loading /> : !current ? (
          <Empty text={STATIC_MODE ? `暂无简报，云端定时任务每日自动生成 ${todayShanghai()} 情报简报` : `暂无简报。点击【生成今日】创建 ${todayShanghai()} 情报简报（规则引擎，无需AI）`} />
        ) : (
          <>
            <div className="flex gap-2 pb-2">
              <button onClick={copy} className="btn-outline flex-1 text-xs">复制简报</button>
              <button onClick={exportMd} className="btn-outline flex-1 text-xs">导出Markdown</button>
            </div>
            <div className="card p-3">
              <div className="md-body" dangerouslySetInnerHTML={{ __html: renderMarkdown(current.markdown) }} />
            </div>
          </>
        )}
      </div>
    </div>
  )
}