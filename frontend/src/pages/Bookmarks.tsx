import { useCallback, useEffect, useState } from 'react'
import { Article } from '../types'
import { api } from '../api'
import { ArticleCard, Empty, Loading, PageHeader } from '../components/ArticleCard'

export default function Bookmarks() {
  const [articles, setArticles] = useState<Article[]>([])
  const [loading, setLoading] = useState(true)

  const load = useCallback(async () => {
    try {
      const a = await api.articles({ bookmarked: true, page_size: 100 })
      setArticles(a.items)
    } catch { /* offline */ }
    setLoading(false)
  }, [])
  useEffect(() => { load() }, [load])

  return (
    <div>
      <PageHeader title="我的收藏" />
      <div className="space-y-2.5 px-3 pt-3">
        {loading ? <Loading /> : articles.length === 0 ? <Empty text="暂无收藏。新闻卡片点击【收藏】即可离线保存" /> : (
          articles.map(a => (
            <ArticleCard key={a.id} article={a}
              onUpdate={u => setArticles(prev => (u.bookmarked ? prev.map(x => (x.id === u.id ? u : x)) : prev.filter(x => x.id !== u.id)))} />
          ))
        )}
      </div>
    </div>
  )
}