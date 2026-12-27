import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { Article, ScoreItem } from '../types'
import { api, fmtTime, STATIC_MODE } from '../api'
import { Loading, PageHeader, ScoreBadge } from '../components/ArticleCard'

const CLAIM_LABEL: Record<string, { text: string; cls: string }> = {
  CONFIRMED_FACT: { text: '已确认事实', cls: 'bg-ok/10 text-ok' },
  REASONABLE_INFERENCE: { text: '合理推断', cls: 'bg-warn/10 text-warn' },
  UNVERIFIED_HYPOTHESIS: { text: '未验证假设', cls: 'bg-slate-200 text-slate-600 dark:bg-navy-700 dark:text-slate-300' },
  RECOMMENDATION: { text: '建议', cls: 'bg-navy-50 text-navy-600 dark:bg-navy-700 dark:text-navy-200' }
}

const SCORE_LABELS: Record<string, string> = {
  manufacturing_investment: '制造投资信号',
  customer_relevance: '目标客户相关性',
  di_relevance: 'DI业务相关性',
  urgency: '项目时间紧迫性',
  source_reliability: '来源可靠性'
}

export default function ArticleDetail() {
  const { id } = useParams()
  const nav = useNavigate()
  const [a, setA] = useState<Article | null>(null)
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)
  const [showContent, setShowContent] = useState(false)

  useEffect(() => {
    if (!id) return
    api.article(id).then(setA).catch(e => setMsg(e.message))
  }, [id])

  if (!a) return <div><PageHeader title="新闻详情" back="" />{msg ? <p className="p-4 text-sm text-risk">{msg}</p> : <Loading />}</div>

  const bookmark = async () => {
    const r = await api.bookmark(a.id)
    setA({ ...a, bookmarked: r.bookmarked })
  }
  const research = async () => {
    setBusy(true)
    try {
      await api.startResearch(a.id)
      nav('/research')
    } catch (e: any) { setMsg(e.message) }
    setBusy(false)
  }
  const fetchContent = async () => {
    setBusy(true); setMsg('正在抓取原文正文…')
    try {
      const r = await api.fetchContent(a.id)
      if (r.ok) { setA(r.article); setMsg('正文已获取并重新分析') }
      else setMsg(r.message)
    } catch (e: any) { setMsg(`抓取失败：${e.message}`) }
    setBusy(false)
  }
  const toOpportunity = () => {
    nav('/opportunities/new', { state: { article: a } })
  }

  const breakdown = a.score_breakdown || {}
  const llmInsights = (breakdown as any).llm_insights

  return (
    <div>
      <PageHeader title="新闻详情" back="" right={STATIC_MODE ? undefined : (
        <button onClick={bookmark} className={`text-xs ${a.bookmarked ? 'text-warn font-bold' : 'text-slate-500'}`}>
          {a.bookmarked ? '★ 已收藏' : '☆ 收藏'}
        </button>
      )} />
      <div className="space-y-3 px-3 pt-3">
        <div className="card p-3">
          <div className="flex items-start gap-2">
            <h1 className="min-w-0 flex-1 text-base font-bold leading-snug break-words">{a.title}</h1>
            <ScoreBadge score={a.score} label={a.importance_label} />
          </div>
          <div className="mt-2 flex flex-wrap gap-x-2 gap-y-1 text-xs text-slate-500 dark:text-slate-400">
            <span className="font-medium text-navy-500 dark:text-navy-200">{a.source_name}</span>
            {a.author && <span>作者：{a.author}</span>}
            <span>{a.published_at ? fmtTime(a.published_at) : '发布时间未确认'}</span>
            <span>采集：{fmtTime(a.collected_at)}</span>
          </div>
          <div className="mt-2 flex flex-wrap gap-1">
            {a.date_status === 'UNKNOWN_DATE' && <span className="chip bg-warn/15 text-warn">UNKNOWN_DATE</span>}
            {a.content_status === 'CONTENT_UNAVAILABLE' && <span className="chip bg-risk/10 text-risk">正文不可用</span>}
            <span className="chip bg-slate-100 text-slate-600 dark:bg-navy-700 dark:text-slate-300">
              可信度 {a.credibility === 'HIGH' ? '高' : a.credibility === 'MEDIUM' ? '中' : '低'}
            </span>
            <span className="chip bg-slate-100 text-slate-600 dark:bg-navy-700 dark:text-slate-300">
              {a.analysis_status === 'LLM' ? 'AI增强分析' : '规则分析'}
            </span>
            {a.category_names.map(c => <span key={c} className="chip bg-navy-50 text-navy-600 dark:bg-navy-700 dark:text-navy-200">{c}</span>)}
          </div>
          {a.summary && (
            <div className="mt-3 rounded-lg bg-navy-50 p-2.5 dark:bg-navy-700/50">
              <p className="text-xs font-semibold text-navy-600 dark:text-navy-200">
                摘要（{a.summary_method === 'LLM' ? 'AI生成' : a.summary_method === 'EXTRACTIVE' ? '原文关键句抽取' : '来源描述'}）
              </p>
              <p className="mt-1 text-[13px] leading-5 break-words">{a.summary}</p>
            </div>
          )}
          <div className="mt-3 flex gap-2">
            {a.url && <a href={a.url} target="_blank" rel="noopener noreferrer" className="btn-primary flex-1 text-xs">查看原文</a>}
            {!STATIC_MODE && <button onClick={research} disabled={busy} className="btn-outline flex-1 text-xs">深度研究</button>}
            {!STATIC_MODE && <button onClick={toOpportunity} className="btn-outline flex-1 text-xs">转为机会</button>}
          </div>
          {!STATIC_MODE && a.content_status !== 'FULL' && a.url && (
            <button onClick={fetchContent} disabled={busy} className="btn-outline mt-2 w-full text-xs">
              {busy ? '处理中…' : '尝试抓取原文正文（公开页面）'}
            </button>
          )}
          {msg && <p className="mt-2 text-xs text-navy-600 dark:text-navy-200">{msg}</p>}
        </div>

        {/* 评分解释 */}
        <div className="card p-3">
          <h2 className="text-sm font-bold">重要性评分 {a.score}/100 · {a.importance_label}</h2>
          <p className="mt-0.5 text-[11px] text-slate-400">评分为规则可解释子项之和，非成交概率</p>
          <div className="mt-2 space-y-2">
            {Object.entries(SCORE_LABELS).map(([key, label]) => {
              const item = breakdown[key] as ScoreItem | undefined
              if (!item) return null
              return (
                <div key={key}>
                  <div className="flex justify-between text-xs">
                    <span>{label}</span><span className="font-semibold">{item.score}/{item.max}</span>
                  </div>
                  <div className="mt-0.5 h-1.5 rounded bg-slate-100 dark:bg-navy-700">
                    <div className="h-1.5 rounded bg-navy-500" style={{ width: `${(item.score / item.max) * 100}%` }} />
                  </div>
                  <p className="mt-0.5 text-[11px] leading-4 text-slate-500 dark:text-slate-400 break-words">{item.reasons.join('；')}</p>
                </div>
              )
            })}
            {breakdown.axial_cap && (
              <p className="text-[11px] text-warn">{(breakdown.axial_cap as ScoreItem).reasons.join('')}</p>
            )}
          </div>
        </div>

        {/* 实体与工艺 */}
        <div className="card p-3">
          <h2 className="text-sm font-bold">识别结果 <span className="chip bg-ok/10 text-ok ml-1">来自原文</span></h2>
          {[
            { label: '关键企业', items: a.companies },
            { label: '观察客户', items: a.customers },
            { label: '关键产品', items: a.products },
            { label: '关键技术', items: a.technologies },
            { label: '制造工艺', items: a.processes }
          ].filter(g => g.items.length > 0).map(g => (
            <div key={g.label} className="mt-2">
              <p className="text-xs text-slate-500">{g.label}</p>
              <div className="mt-1 flex flex-wrap gap-1">
                {g.items.map(i => <span key={i} className="chip bg-slate-100 dark:bg-navy-700">{i}</span>)}
              </div>
            </div>
          ))}
          {a.companies.length === 0 && a.processes.length === 0 && (
            <p className="mt-2 text-xs text-slate-400">未识别到结构化实体</p>
          )}
        </div>

        {/* 投资信号 */}
        {a.investment_signals.length > 0 && (
          <div className="card p-3">
            <h2 className="text-sm font-bold">制造投资信号</h2>
            <div className="mt-2 space-y-1.5">
              {a.investment_signals.map(s => (
                <div key={s.signal} className="flex items-start gap-2 text-xs">
                  <span className={`chip ${s.level === 'STRONG' ? 'bg-risk/10 text-risk' : 'bg-warn/10 text-warn'}`}>{s.signal}</span>
                  <span className="min-w-0 flex-1 leading-5 text-slate-500 dark:text-slate-400">{s.reason}</span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* DI机会 */}
        {a.di_opportunities.length > 0 && (
          <div className="card p-3">
            <h2 className="text-sm font-bold">西门子DI潜在机会 <span className="chip bg-warn/10 text-warn ml-1">推断·待核实</span></h2>
            <div className="mt-2 space-y-2.5">
              {a.di_opportunities.map(o => (
                <div key={o.need} className="rounded-lg border border-slate-200 p-2.5 dark:border-navy-700">
                  <p className="text-[13px] font-semibold">{o.need}</p>
                  <div className="mt-1 flex flex-wrap gap-1">
                    {o.solutions.map(s => <span key={s} className="chip bg-navy-50 text-navy-600 dark:bg-navy-700 dark:text-navy-200">{s}</span>)}
                  </div>
                  <p className="mt-1 text-[11px] leading-4 text-slate-500 dark:text-slate-400">{o.note}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* LLM洞察 */}
        {llmInsights && (
          <div className="card p-3">
            <h2 className="text-sm font-bold">AI补充洞察</h2>
            {llmInsights.key_facts?.map((f: any, i: number) => (
              <div key={i} className="mt-2 text-xs">
                <span className={`chip ${CLAIM_LABEL[f.claim_type]?.cls || ''}`}>{CLAIM_LABEL[f.claim_type]?.text || f.claim_type}</span>
                <p className="mt-1 leading-5">{f.text}</p>
                {f.evidence && <p className="text-[11px] text-slate-400">依据：{f.evidence}</p>}
              </div>
            ))}
            {llmInsights.followup_suggestions?.length > 0 && (
              <ul className="mt-2 list-disc pl-4 text-xs leading-5">
                {llmInsights.followup_suggestions.map((s: string, i: number) => <li key={i}>{s}</li>)}
              </ul>
            )}
          </div>
        )}

        {/* 同事件多媒体报道 */}
        {(a.event_sources?.length ?? 0) > 1 && (
          <div className="card p-3">
            <h2 className="text-sm font-bold">同一事件的其他媒体报道</h2>
            <div className="mt-2 space-y-1.5">
              {a.event_sources!.filter(s => s.article_id !== a.id).map((s, i) => (
                <a key={i} href={s.url} target="_blank" rel="noopener noreferrer"
                  className="block text-xs text-navy-500 underline dark:text-navy-200 break-all">
                  {s.source_name} · {s.published_at ? fmtTime(s.published_at) : '时间未确认'}
                </a>
              ))}
            </div>
          </div>
        )}

        {/* 正文 */}
        {a.content_text && (
          <div className="card p-3">
            <button onClick={() => setShowContent(!showContent)} className="flex w-full items-center justify-between text-sm font-bold">
              已缓存正文（离线可读）
              <span className="text-xs text-slate-400">{showContent ? '收起' : '展开'}</span>
            </button>
            {showContent && (
              <p className="mt-2 whitespace-pre-wrap text-[13px] leading-6 break-words">{a.content_text}</p>
            )}
          </div>
        )}
        {!a.content_text && a.raw_summary && (
          <div className="card p-3">
            <h2 className="text-sm font-bold">来源描述（真实获取）</h2>
            <p className="mt-1 whitespace-pre-wrap text-[13px] leading-6 break-words">{a.raw_summary}</p>
          </div>
        )}
        {a.note && (
          <div className="card p-3">
            <h2 className="text-sm font-bold">我的备注</h2>
            <p className="mt-1 text-[13px]">{a.note}</p>
          </div>
        )}
        <p className="pb-2 text-center text-[11px] text-slate-400">
          分析引擎：{a.analysis_status === 'LLM' ? 'LLM增强（规则评分底座）' : '规则引擎（无AI依赖）'} · 推断内容不构成已确认项目
        </p>
      </div>
    </div>
  )
}