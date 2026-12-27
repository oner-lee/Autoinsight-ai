import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Customer } from '../types'
import { api, STATIC_MODE } from '../api'
import { Empty, Loading, PageHeader } from '../components/ArticleCard'

const EMPTY = {
  name: '', priority: 3, sector: '', business_domain: '', products: [] as string[], factories: [] as any[],
  technologies: [] as string[], processes: [] as string[], existing_standards: '', notes: '', aliases: [] as string[]
}

const SECTORS: { code: string; name: string }[] = [
  { code: 'OEM', name: '整车/商用车' },
  { code: 'EDRIVE', name: '电驱/电机/电控' },
  { code: 'ICE', name: '传统动力总成' },
  { code: 'CHASSIS', name: '线控底盘' },
  { code: 'AXIAL', name: '轴向磁通电机' },
  { code: 'MFG', name: '制造工艺/装备' },
  { code: 'INDAI', name: '工业AI/自动化' },
  { code: 'LOGISTICS', name: '智能物流' },
  { code: '', name: '其他' },
]

export default function Customers() {
  const [customers, setCustomers] = useState<Customer[]>([])
  const [loading, setLoading] = useState(true)
  const [editing, setEditing] = useState<any | null>(null)
  const [msg, setMsg] = useState('')
  const [sectorFilter, setSectorFilter] = useState('ALL')
  const [search, setSearch] = useState('')

  const load = useCallback(async () => {
    try { setCustomers(await api.customers()) } catch (e: any) { setMsg(e.message) }
    setLoading(false)
  }, [])
  useEffect(() => { load() }, [load])

  const save = async () => {
    try {
      const payload = {
        ...editing,
        products: typeof editing.products === 'string' ? editing.products.split(/[,，]/).map((s: string) => s.trim()).filter(Boolean) : editing.products,
        technologies: typeof editing.technologies === 'string' ? editing.technologies.split(/[,，]/).map((s: string) => s.trim()).filter(Boolean) : editing.technologies,
        aliases: typeof editing.aliases === 'string' ? editing.aliases.split(/[,，]/).map((s: string) => s.trim()).filter(Boolean) : editing.aliases
      }
      if (editing.id) await api.updateCustomer(editing.id, payload)
      else await api.createCustomer(payload)
      setEditing(null); load()
    } catch (e: any) { setMsg(e.message) }
  }

  const remove = async (c: Customer) => {
    if (!confirm(`删除客户「${c.name}」？`)) return
    await api.deleteCustomer(c.id)
    load()
  }

  const kw = search.trim().toLowerCase()
  const filtered = customers.filter(c =>
    (sectorFilter === 'ALL' || (c.sector || '') === sectorFilter) &&
    (!kw || c.name.toLowerCase().includes(kw) || c.business_domain.toLowerCase().includes(kw) ||
      c.aliases.some(a => a.toLowerCase().includes(kw))))
  const groups = SECTORS.map(s => ({ ...s, list: filtered.filter(c => (c.sector || '') === s.code) })).filter(g => g.list.length > 0)

  return (
    <div>
      <PageHeader title="客户观察清单" back="/profile" right={STATIC_MODE ? undefined : (
        <button onClick={() => setEditing({ ...EMPTY })} className="btn-primary !py-1.5 text-xs">+ 新增</button>
      )} />
      <div className="space-y-2 px-3 pt-3">
        {msg && <p className="card p-2 text-xs text-warn">{msg}</p>}
        <input className="input" placeholder="搜索企业名/别名/业务领域" value={search} onChange={e => setSearch(e.target.value)} />
        <div className="flex gap-1.5 overflow-x-auto pb-1 [-ms-overflow-style:none] [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
          <button onClick={() => setSectorFilter('ALL')} className={`chip shrink-0 whitespace-nowrap ${sectorFilter === 'ALL' ? 'bg-navy-700 text-white dark:bg-navy-500' : 'bg-slate-100 dark:bg-navy-700'}`}>全部 {customers.length}</button>
          {SECTORS.map(s => {
            const n = customers.filter(c => (c.sector || '') === s.code).length
            if (!n) return null
            return <button key={s.code || 'OTHER'} onClick={() => setSectorFilter(s.code)} className={`chip shrink-0 whitespace-nowrap ${sectorFilter === s.code ? 'bg-navy-700 text-white dark:bg-navy-500' : 'bg-slate-100 dark:bg-navy-700'}`}>{s.name} {n}</button>
          })}
        </div>
        {loading ? <Loading /> : filtered.length === 0 ? <Empty text="无匹配的观察客户" /> : groups.map(g => (
          <div key={g.code || 'OTHER'}>
            <p className="px-1 pb-1 pt-2 text-xs font-bold text-slate-500 dark:text-slate-400">{g.name} · {g.list.length}家</p>
            <div className="space-y-2">
              {g.list.map(c => (
          <div key={c.id} className="card p-3">
            <div className="flex items-start justify-between">
              <Link to={`/customers/${c.id}`} className="min-w-0 flex-1">
                <p className="text-sm font-bold">{c.name}
                  {c.priority === 1 && <span className="chip ml-1.5 bg-risk/10 text-risk">重点</span>}
                </p>
                <p className="mt-0.5 text-xs text-slate-500 break-words">{c.business_domain}</p>
                <div className="mt-1.5 flex flex-wrap gap-1">
                  {c.products.slice(0, 5).map(p => <span key={p} className="chip bg-slate-100 dark:bg-navy-700">{p}</span>)}
                </div>
                {c.existing_standards && (
                  <p className="mt-1.5 text-[11px] leading-4 text-warn line-clamp-2">现有标准：{c.existing_standards}</p>
                )}
              </Link>
              {!STATIC_MODE && (
                <div className="flex flex-col gap-1 pl-2">
                  <button onClick={() => setEditing({ ...c, products: c.products.join(', '), technologies: c.technologies.join(', '), aliases: c.aliases.join(', ') })}
                    className="btn-outline !px-2 !py-1 text-xs">编辑</button>
                  <button onClick={() => remove(c)} className="btn-outline !px-2 !py-1 text-xs !text-risk">删除</button>
                </div>
              )}
            </div>
          </div>
              ))}
            </div>
          </div>
        ))}
      </div>

      {editing && (
        <div className="fixed inset-0 z-50 flex items-end bg-black/40 sm:items-center sm:justify-center" onClick={() => setEditing(null)}>
          <div className="safe-bottom max-h-[85vh] w-full max-w-lg overflow-y-auto rounded-t-2xl bg-white p-4 dark:bg-navy-800 sm:rounded-2xl" onClick={e => e.stopPropagation()}>
            <h2 className="text-base font-bold">{editing.id ? '编辑客户' : '新增客户'}</h2>
            <div className="mt-3 space-y-2.5">
              <input className="input" placeholder="客户名称 *" value={editing.name} onChange={e => setEditing({ ...editing, name: e.target.value })} />
              <input className="input" placeholder="业务领域" value={editing.business_domain} onChange={e => setEditing({ ...editing, business_domain: e.target.value })} />
              <select className="input" value={editing.sector || ''} onChange={e => setEditing({ ...editing, sector: e.target.value })}>
                {SECTORS.map(s => <option key={s.code || 'OTHER'} value={s.code}>{s.name}</option>)}
              </select>
              <input className="input" placeholder="别名（逗号分隔，用于新闻识别）" value={editing.aliases} onChange={e => setEditing({ ...editing, aliases: e.target.value })} />
              <input className="input" placeholder="关注产品（逗号分隔）" value={editing.products} onChange={e => setEditing({ ...editing, products: e.target.value })} />
              <input className="input" placeholder="关注技术（逗号分隔）" value={editing.technologies} onChange={e => setEditing({ ...editing, technologies: e.target.value })} />
              <select className="input" value={editing.priority} onChange={e => setEditing({ ...editing, priority: Number(e.target.value) })}>
                <option value={1}>优先级1（重点）</option><option value={2}>优先级2</option><option value={3}>优先级3</option>
              </select>
              <textarea className="input min-h-[60px]" placeholder="现有标准体系（如Transline机加工标准）" value={editing.existing_standards} onChange={e => setEditing({ ...editing, existing_standards: e.target.value })} />
              <textarea className="input min-h-[60px]" placeholder="备注" value={editing.notes} onChange={e => setEditing({ ...editing, notes: e.target.value })} />
              <p className="text-[11px] text-slate-400">工厂信息请在客户详情页添加并提供来源，系统不自动生成工厂。</p>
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