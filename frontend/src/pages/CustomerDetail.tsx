import { useCallback, useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { Article, Customer, Opportunity } from '../types'
import { api, STATIC_MODE } from '../api'
import { ArticleCard, Empty, Loading, PageHeader } from '../components/ArticleCard'

export default function CustomerDetail() {
  const { id } = useParams()
  const [c, setC] = useState<Customer | null>(null)
  const [articles, setArticles] = useState<Article[]>([])
  const [opps, setOpps] = useState<Opportunity[]>([])
  const [msg, setMsg] = useState('')
  const [factoryName, setFactoryName] = useState('')
  const [factorySource, setFactorySource] = useState('')

  const load = useCallback(async () => {
    if (!id) return
    try {
      const cs = await api.customers()
      const found = cs.find(x => x.id === Number(id))
      if (!found) { setMsg('客户不存在'); return }
      setC(found)
      const [arts, os] = await Promise.all([
        api.customerArticles(Number(id)),
        api.opportunities(STATIC_MODE ? {} : { customer: found.name })
      ])
      setArticles(arts)
      setOpps(STATIC_MODE ? os.filter(o => o.customer === found.name) : os)
    } catch (e: any) { setMsg(e.message) }
  }, [id])
  useEffect(() => { load() }, [load])

  const addFactory = async () => {
    if (!c || !factoryName.trim()) return
    if (!factorySource.trim()) { setMsg('工厂信息必须提供来源（URL或说明），不能凭空记录'); return }
    const factories = [...c.factories, { name: factoryName.trim(), source_url: factorySource.trim(), confirmed: false }]
    const updated = await api.updateCustomer(c.id, { ...c, factories })
    setC(updated); setFactoryName(''); setFactorySource(''); setMsg('')
  }

  const confirmFactory = async (idx: number) => {
    if (!c) return
    const factories = c.factories.map((f, i) => (i === idx ? { ...f, confirmed: true } : f))
    setC(await api.updateCustomer(c.id, { ...c, factories }))
  }

  const removeFactory = async (idx: number) => {
    if (!c) return
    setC(await api.updateCustomer(c.id, { ...c, factories: c.factories.filter((_, i) => i !== idx) }))
  }

  if (!c) return <div><PageHeader title="客户档案" back="/customers" />{msg ? <p className="p-4 text-sm text-risk">{msg}</p> : <Loading />}</div>

  return (
    <div>
      <PageHeader title={c.name} back="/customers" />
      <div className="space-y-3 px-3 pt-3">
        <div className="card p-3">
          <h2 className="text-sm font-bold">Customer Intelligence Profile</h2>
          <p className="mt-1 text-xs text-slate-500">{c.business_domain}</p>
          {c.aliases.length > 0 && <p className="mt-1 text-[11px] text-slate-400 break-words">别名：{c.aliases.join('、')}</p>}
          {c.products.length > 0 && (
            <div className="mt-2 flex flex-wrap gap-1">
              {c.products.map(p => <span key={p} className="chip bg-slate-100 dark:bg-navy-700">{p}</span>)}
            </div>
          )}
          {c.existing_standards && (
            <p className="mt-2 rounded-lg bg-warn/10 p-2 text-xs leading-5 text-warn">{c.existing_standards}</p>
          )}
          {c.notes && <p className="mt-2 text-[11px] text-slate-400">{c.notes}</p>}
        </div>

        <div className="card p-3">
          <h2 className="text-sm font-bold">已记录工厂（需来源，不自动生成）</h2>
          {c.factories.length === 0 && <p className="mt-1 text-xs text-slate-400">暂无工厂记录</p>}
          <div className="mt-2 space-y-1.5">
            {c.factories.map((f, i) => (
              <div key={i} className="flex items-start justify-between gap-2 text-xs">
                <div className="min-w-0">
                  <p className="font-medium break-words">{f.name}
                    <span className={`chip ml-1 ${f.confirmed ? 'bg-ok/10 text-ok' : 'bg-warn/10 text-warn'}`}>{f.confirmed ? '已确认' : '待核实'}</span>
                  </p>
                  <p className="text-[11px] text-slate-400 break-all">来源：{f.source_url || '未提供'}</p>
                </div>
                {!STATIC_MODE && (
                  <div className="flex shrink-0 gap-1">
                    {!f.confirmed && <button onClick={() => confirmFactory(i)} className="text-ok">确认</button>}
                    <button onClick={() => removeFactory(i)} className="text-risk">删</button>
                  </div>
                )}
              </div>
            ))}
          </div>
          {!STATIC_MODE && (
            <div className="mt-2 space-y-1.5">
              <input className="input" placeholder="工厂名称（如：玉林电驱工厂）" value={factoryName} onChange={e => setFactoryName(e.target.value)} />
              <div className="flex gap-2">
                <input className="input flex-1" placeholder="来源URL或说明 *" value={factorySource} onChange={e => setFactorySource(e.target.value)} />
                <button onClick={addFactory} className="btn-primary text-xs">添加</button>
              </div>
            </div>
          )}
          {msg && <p className="mt-1 text-xs text-warn">{msg}</p>}
        </div>

        {opps.length > 0 && (
          <div className="card p-3">
            <h2 className="text-sm font-bold">潜在投资机会</h2>
            <div className="mt-2 space-y-1.5">
              {opps.map(o => (
                <p key={o.id} className="text-xs break-words">· {o.name} <span className="text-slate-400">({o.stage})</span></p>
              ))}
            </div>
          </div>
        )}

        <div>
          <h2 className="pb-2 text-sm font-bold">历史相关新闻（{articles.length}）</h2>
          <div className="space-y-2.5">
            {articles.length === 0 && <Empty text="暂无该客户相关新闻" />}
            {articles.map(a => (
              <ArticleCard key={a.id} article={a}
                onUpdate={u => setArticles(prev => prev.map(x => (x.id === u.id ? u : x)))} />
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}