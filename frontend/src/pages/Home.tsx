import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Article, Stats, Health } from '../types'
import { api, fmtTime, todayShanghai, STATIC_MODE } from '../api'
import { ArticleCard, CategoryTabs, Empty, Loading } from '../components/ArticleCard'
import { useOnline } from '../App'

export default function Home() {
  const online = useOnline()
  const [stats, setStats] = useState<Stats | null>(null)
  const [health, setHealth] = useState<Health | null>(null)
  const [articles, setArticles] = useState<Article[]>([])
  const [total, setTotal] = useState(0)
  const [category, setCategory] = useState('')
  const [sort, setSort] = useState<'time' | 'score'>('time')
  const [page, setPage] = useState(1)
  const [loading, setLoading] = useState(true)
  const [collecting, setCollecting] = useState(false)
  const [msg, setMsg] = useState('')

  const load = useCallback(async () => {
    // 统计/健康与文章列表解耦：任一失败不拖垮其他卡片
    api.stats().then(setStats).catch(() => {})
    api.health().then(setHealth).catch(() => {})
    try {
      const a = await api.articles({ category, sort, page, page_size: 15 })
      setArticles(prev => (page === 1 ? a.items : [...prev, ...a.items]))
      setTotal(a.total)
    } catch (e: any) {
      setMsg(online ? `加载失败：${e.message}` : '离线且无缓存数据')
    }
    setLoading(false)
  }, [category, sort, page, online])

  useEffect(() => { load() }, [load])
  useEffect(() => { setPage(1); setArticles([]) }, [category, sort])

  const collect = async (hours: number) => {
    if (!online) { setMsg('离线状态无法采集，请连接网络'); return }
    setCollecting(true); setMsg('')
    try {
      await api.collectAll(hours)
      setMsg(`采集已在服务器后台启动（过去${hours}小时），约1分钟后刷新查看`)
      setTimeout(() => { setPage(1); load() }, 60000)
    } catch (e: any) { setMsg(e.message) }
    setCollecting(false)
  }

  return (
    <div>
      <header className="bg-navy-800 px-3 pb-3 pt-4 text-white dark:bg-navy-900">
        <div className="flex items-center justify-between">
          <div className="min-w-0">
            <h1 className="text-lg font-bold tracking-wide">AutoInsight AI</h1>
            <p className="truncate text-xs text-navy-200">汽车产业智能情报雷达 · {todayShanghai()}</p>
          </div>
          <div className="flex shrink-0 gap-1.5">
            {!STATIC_MODE && <Link to="/import" className="btn whitespace-nowrap bg-navy-600 !px-2.5 !py-1.5 text-xs text-white">+ 导入</Link>}
            <Link to="/briefings" className="btn whitespace-nowrap bg-navy-600 !px-2.5 !py-1.5 text-xs text-white">简报</Link>
          </div>
        </div>
        <div className="mt-2 flex items-center justify-between text-[11px] text-navy-200">
          <span>
            {health?.last_collection
              ? `最近更新 ${fmtTime(health.last_collection.finished_at || health.last_collection.started_at)}`
              : '尚未采集'}
            {health && ` · 引擎: ${health.intelligence_provider === 'RULE' ? '规则分析' : 'AI增强'}`}
          </span>
          {STATIC_MODE ? (
            <span className="rounded bg-white/15 px-2 py-1 text-[11px] text-white">每日自动更新</span>
          ) : (
            <button onClick={() => collect(24)} disabled={collecting}
              className="btn bg-white/15 !px-2.5 !py-1 text-[11px] text-white">
              {collecting ? '采集中…' : '立即更新'}
            </button>
          )}
        </div>
        {msg && <p className="mt-1.5 rounded bg-white/10 px-2 py-1 text-[11px]">{msg}</p>}
        <div className="mt-3 grid grid-cols-4 gap-2">
          {[
            { label: '今日新增', value: stats?.today_new, to: '/discover' },
            { label: '重点新闻', value: stats?.today_high, to: '/discover?min_score=75' },
            { label: '潜在机会', value: stats?.open_opportunities, to: '/opportunities' },
            { label: '客户动态', value: stats?.customer_dynamic_7d, to: '/customers' }
          ].map(c => (
            <Link key={c.label} to={c.to} className="rounded-lg bg-white/10 px-1 py-2 text-center">
              <div className="text-lg font-bold leading-none">{c.value ?? '—'}</div>
              <div className="mt-1 text-[10px] text-navy-200">{c.label}</div>
            </Link>
          ))}
        </div>
      </header>

      <div className="px-3">
        <CategoryTabs value={category} onChange={setCategory} />
        <div className="flex items-center justify-between pb-1">
          <span className="text-xs text-slate-500">{total} 条情报</span>
          <div className="flex gap-1 text-xs">
            <button onClick={() => setSort('time')} className={`rounded px-2 py-1 ${sort === 'time' ? 'bg-navy-700 text-white' : 'text-slate-500'}`}>最新</button>
            <button onClick={() => setSort('score')} className={`rounded px-2 py-1 ${sort === 'score' ? 'bg-navy-700 text-white' : 'text-slate-500'}`}>重要性</button>
          </div>
        </div>
        {loading ? <Loading /> : (
          <div className="space-y-2.5">
            {articles.length === 0 && <Empty text={total === 0 ? (STATIC_MODE ? '暂无新闻，等待每日自动采集更新' : '暂无新闻。点击右上角【立即更新】采集真实新闻') : '该分类暂无新闻'} />}
            {articles.map(a => (
              <ArticleCard key={a.id} article={a}
                onUpdate={u => setArticles(prev => prev.map(x => (x.id === u.id ? u : x)))} />
            ))}
            {articles.length < total && (
              <button onClick={() => setPage(p => p + 1)} className="btn-outline w-full">加载更多</button>
            )}
          </div>
        )}
      </div>
    </div>
  )
}