import { useCallback, useEffect, useRef, useState } from 'react'
import { ResearchTaskInfo } from '../types'
import { api, fmtTime, STATIC_MODE } from '../api'
import { Empty, Loading, PageHeader } from '../components/ArticleCard'
import { renderMarkdown } from '../md'

export default function Research() {
  const [tasks, setTasks] = useState<ResearchTaskInfo[]>([])
  const [report, setReport] = useState<any | null>(null)
  const [loading, setLoading] = useState(true)
  const timer = useRef<number | null>(null)

  const load = useCallback(async () => {
    try {
      const ts = await api.researchTasks()
      setTasks(ts)
      return ts
    } catch { return [] }
  }, [])

  useEffect(() => {
    load().then(ts => {
      setLoading(false)
      // 有进行中任务时轮询
      if (ts.some(t => t.status === 'PENDING' || t.status === 'RUNNING')) {
        timer.current = window.setInterval(async () => {
          const latest = await load()
          if (!latest.some(t => t.status === 'PENDING' || t.status === 'RUNNING')) {
            if (timer.current) clearInterval(timer.current)
          }
        }, 2500)
      }
    })
    return () => { if (timer.current) clearInterval(timer.current) }
  }, [load])

  const openReport = async (id: number) => {
    setReport(await api.researchReport(id))
    window.scrollTo(0, 0)
  }

  const exportMd = () => {
    if (!report) return
    const blob = new Blob([report.markdown], { type: 'text/markdown;charset=utf-8' })
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `研究报告_${report.id}.md`
    a.click()
    URL.revokeObjectURL(a.href)
  }

  if (report) {
    return (
      <div>
        <PageHeader title="深度研究报告" back="" right={
          <button onClick={() => setReport(null)} className="btn-outline !py-1.5 text-xs">返回列表</button>
        } />
        <div className="space-y-2 px-3 pt-3">
          {!report.search_available && (
            <p className="card border-warn/40 p-2.5 text-xs leading-5 text-warn">
              研究受限：联网搜索服务未配置，本报告基于新闻原文与库内关联信息生成，未使用虚构搜索结果。配置后端 SEARCH_API_KEY 后可启用全网检索。
            </p>
          )}
          <div className="flex gap-2">
            <button onClick={exportMd} className="btn-outline flex-1 text-xs">导出Markdown</button>
            <button onClick={async () => { await navigator.clipboard.writeText(report.markdown) }} className="btn-outline flex-1 text-xs">复制报告</button>
          </div>
          <div className="card p-3">
            <div className="md-body" dangerouslySetInnerHTML={{ __html: renderMarkdown(report.markdown) }} />
          </div>
        </div>
      </div>
    )
  }

  return (
    <div>
      <PageHeader title="深度研究" back="/profile" />
      <div className="space-y-2 px-3 pt-3">
        {loading ? <Loading /> : tasks.length === 0 ? <Empty text={STATIC_MODE ? '暂无研究任务（静态展示版仅展示历史报告）' : '暂无研究任务。在新闻卡片点击【深度研究】启动'} /> : tasks.map(t => (
          <div key={t.id} className="card p-3">
            <p className="text-sm font-semibold leading-snug break-words">{t.article_title}</p>
            <div className="mt-1.5 flex items-center justify-between text-xs">
              <span className={
                t.status === 'DONE' ? 'text-ok' : t.status === 'FAILED' ? 'text-risk' :
                t.status === 'LIMITED' ? 'text-warn' : 'text-navy-500 dark:text-navy-200'
              }>
                {t.status === 'PENDING' || t.status === 'RUNNING' ? `⏳ ${t.progress || '排队中'}` :
                 t.status === 'DONE' ? '✓ 完成' : t.status === 'LIMITED' ? '⚠ 完成（研究受限）' : `✗ 失败`}
              </span>
              <span className="text-slate-400">{fmtTime(t.created_at)} · {t.provider === 'LLM' ? 'AI增强' : '规则版'}</span>
            </div>
            {t.error && <p className="mt-1 text-xs text-risk break-words">{t.error}</p>}
            {t.report_id && (
              <button onClick={() => openReport(t.report_id!)} className="btn-primary mt-2 w-full !py-1.5 text-xs">查看研究报告</button>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}