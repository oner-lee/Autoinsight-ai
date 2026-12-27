import { useCallback, useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Article } from '../types'
import { api, STATIC_MODE } from '../api'
import { ArticleCard, CategoryTabs, Empty, Loading, PageHeader } from '../components/ArticleCard'

export default function Discover() {
  const [params] = useSearchParams()
  const [q, setQ] = useState('')
  const [input, setInput] = useState('')
  const [category, setCategory] = useState('')
  const [customer, setCustomer] = useState('')
  const [customers, setCustomers] = useState<string[]>([])
  const [days, setDays] = useState(0)
  const [minScore, setMinScore] = useState(Number(params.get('min_score') || 0))
  const [articles, setArticles] = useState<Article[]>([])
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [loading, setLoading] = useState(true)

  useEffect(() => { api.customers().then(cs => setCustomers(cs.map(c => c.name))).catch(() => {}) }, [])

  const load = useCallback(async () => {
    setLoading(true)
    try {
      if (STATIC_MODE && q) {
        // 静态模式关键词搜索：全量快照前端过滤（标题/摘要/来源/企业/客户）
        const all = await api.articles({ page: 1, page_size: 10000, sort: 'time' })
        const kw = q.toLowerCase()
        const hit = all.items.filter((a: Article) =>
          [a.title, a.summary, a.source_name, ...(a.companies || []), ...(a.customers || [])]
            .some(t => (t || '').toLowerCase().includes(kw)) &&
          (!category || (a.categories || []).includes(category)) &&
          (!customer || (a.customers || []).includes(customer) || (a.companies || []).includes(customer)))
        setArticles(hit)
        setTotal(hit.length)
      } else {
        const a = await api.articles(STATIC_MODE
          ? { category, customer, days, min_score: minScore, page: 1, page_size: 15, sort: 'time' }
          : { q, category, customer, days, min_score: minScore, page, page_size: 15, sort: 'time' })
        setArticles(prev => (page === 1 ? a.items : [...prev, ...a.items]))
        setTotal(a.total)
      }
    } catch { /* 离线时保留已有 */ }
    setLoading(false)
  }, [q, category, customer, days, minScore, page])

  useEffect(() => { load() }, [load])
  useEffect(() => { setPage(1); setArticles([]) }, [q, category, customer, days, minScore])

  return (
    <div>
      <PageHeader title="发现 · 搜索与筛选" />
      <div className="px-3 pt-2">
        <form onSubmit={e => { e.preventDefault(); setQ(input.trim()) }} className="flex gap-2">
          <input value={input} onChange={e => setInput(e.target.value)} className="input flex-1"
            placeholder="搜索新闻 / 客户名称 / 企业 / 工艺…" />
          <button type="submit" className="btn-primary">搜索</button>
        </form>
        <CategoryTabs value={category} onChange={setCategory} />
        <div className="flex flex-wrap items-center gap-2 pb-2 text-xs">
          <select value={customer} onChange={e => setCustomer(e.target.value)} className="input !w-auto !py-1.5">
            <option value="">全部客户</option>
            {customers.map(c => <option key={c} value={c}>{c}</option>)}
          </select>
          <select value={days} onChange={e => setDays(Number(e.target.value))} className="input !w-auto !py-1.5">
            <option value={0}>全部时间</option>
            <option value={1}>过去24小时</option>
            <option value={3}>过去3天</option>
            <option value={7}>过去7天</option>
            <option value={30}>过去30天</option>
          </select>
          <select value={minScore} onChange={e => setMinScore(Number(e.target.value))} className="input !w-auto !py-1.5">
            <option value={0}>全部评分</option>
            <option value={90}>90+ 高度关注</option>
            <option value={75}>75+ 重点跟踪</option>
            <option value={60}>60+ 行业观察</option>
          </select>
        </div>
        <p className="pb-2 text-xs text-slate-500">{total} 条结果{q && ` · 关键词“${q}”`}</p>
        {loading && articles.length === 0 ? <Loading /> : (
          <div className="space-y-2.5">
            {articles.length === 0 && !loading && <Empty text="没有匹配的新闻" />}
            {articles.map(a => (
              <ArticleCard key={a.id} article={a}
                onUpdate={u => setArticles(prev => prev.map(x => (x.id === u.id ? u : x)))} />
            ))}
            {!STATIC_MODE && articles.length < total && (
              <button onClick={() => setPage(p => p + 1)} className="btn-outline w-full">加载更多</button>
            )}
          </div>
        )}
      </div>
    </div>
  )
}