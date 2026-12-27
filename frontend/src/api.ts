// API客户端：默认同源/代理访问后端，密钥永不出现在前端。
// 静态托管（如Netlify）时可在部署包的 config.js 中设置 window.AUTOINSIGHT_API_BASE 指向公网后端。
declare global { interface Window { AUTOINSIGHT_API_BASE?: string; AUTOINSIGHT_STATIC?: boolean } }
const BASE = (typeof window !== 'undefined' && window.AUTOINSIGHT_API_BASE
  ? window.AUTOINSIGHT_API_BASE.replace(/\/+$/, '')
  : '') + '/api'

// 静态只读模式（Netlify+GitHub Actions每日导出）：读取 /data/*.json 快照
export const STATIC_MODE = typeof window !== 'undefined' && window.AUTOINSIGHT_STATIC === true
const STATIC_MSG = '静态展示版：数据每日自动更新；此操作需连接完整版后端'

// 与后端导出脚本一致的文件名规则：剔除零值/空值参数，page_size→size，按参数名排序拼 key-value
function snapFile(path: string): string {
  const [p, qs] = path.split('?')
  const parts = p.split('/').filter(Boolean)
  const params = new URLSearchParams(qs || '')
  const norm: [string, string][] = []
  // 参数名与导出脚本一致：category→cat、min_score→ms，page_size→size
  const keyMap: Record<string, string> = { page_size: 'size', category: 'cat', min_score: 'ms' }
  params.forEach((v, k) => {
    if (v === '' || v === '0' || v === 'false') return
    norm.push([keyMap[k] || k, v])
  })
  norm.sort((a, b) => a[0].localeCompare(b[0]))
  const suffix = norm.map(([k, v]) => `${k}-${v}`).join('_')
  let name: string
  if (parts[0] === 'articles' && parts.length === 1) {
    // 全量快照（关键词搜索用）
    name = params.get('page_size') === '10000' ? 'articles_all'
      : 'articles' + (suffix ? '_' + suffix : '')
  } else if (parts[0] === 'articles' && parts.length === 2) {
    name = `article_${parts[1]}`
  } else if (parts[0] === 'customers' && parts.length === 3 && parts[2] === 'articles') {
    name = `customer_${parts[1]}_articles`
  } else if (parts[0] === 'briefings' && parts.length === 2) {
    name = `briefing_${parts[1]}`
  } else if (parts[0] === 'research' && parts[1] === 'reports' && parts.length === 3) {
    name = `research_report_${parts[2]}`
  } else if (parts[0] === 'research' && parts[1] === 'tasks' && parts.length === 2) {
    name = 'research_tasks'
  } else if (parts[0] === 'research' && parts[1] === 'reports' && parts.length === 2) {
    name = 'research_reports'
  } else if (parts[0] === 'ai' && parts[1] === 'status') {
    name = 'ai_status'
  } else {
    name = parts.join('_') + (suffix ? '_' + suffix : '')
  }
  // 基于部署路径解析（支持 GitHub Pages 子路径与 Netlify 根路径）
  return new URL(`data/${name}.json`, document.baseURI).href
}

const snapCache = new Map<string, Promise<any>>()
function snapGet(path: string): Promise<any> {
  const url = snapFile(path)
  if (!snapCache.has(url)) {
    snapCache.set(url, fetch(url).then(r => {
      if (!r.ok) throw new Error(`静态数据缺失(${r.status})：${url}，请等待每日自动更新或调整筛选条件`)
      return r.json()
    }))
  }
  return snapCache.get(url)!
}

async function req<T>(path: string, options?: RequestInit): Promise<T> {
  if (STATIC_MODE) {
    if (options?.method && options.method !== 'GET') throw new Error(STATIC_MSG)
    return snapGet(path) as Promise<T>
  }
  const resp = await fetch(BASE + path, {
    headers: { 'Content-Type': 'application/json' },
    ...options
  })
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`
    try {
      const data = await resp.json()
      detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail || data)
    } catch { /* ignore */ }
    throw new Error(detail)
  }
  return resp.json()
}

export const api = {
  health: () => req<any>('/health'),
  stats: () => req<any>('/stats'),
  categories: () => req<any[]>('/categories'),
  articles: (params: Record<string, string | number | boolean>) => {
    const qs = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v !== '' && v !== undefined && v !== false) qs.set(k, String(v))
    })
    return req<{ total: number; page: number; items: any[] }>(`/articles?${qs}`)
  },
  article: (id: string) => req<any>(`/articles/${id}`),
  bookmark: (id: string) => req<any>(`/articles/${id}/bookmark`, { method: 'POST' }),
  reanalyze: (id: string) => req<any>(`/articles/${id}/reanalyze`, { method: 'POST' }),
  fetchContent: (id: string) => req<any>(`/articles/${id}/fetch-content`, { method: 'POST' }),
  importUrl: (data: any) => req<any>('/import/url', { method: 'POST', body: JSON.stringify(data) }),
  importText: (data: any) => req<any>('/import/text', { method: 'POST', body: JSON.stringify(data) }),
  sources: () => req<any[]>('/sources'),
  createSource: (data: any) => req<any>('/sources', { method: 'POST', body: JSON.stringify(data) }),
  updateSource: (id: number, data: any) => req<any>(`/sources/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  deleteSource: (id: number) => req<any>(`/sources/${id}`, { method: 'DELETE' }),
  collectSource: (id: number, hours: number) => req<any>(`/sources/${id}/collect?window_hours=${hours}`, { method: 'POST' }),
  collectAll: (hours: number) => req<any>(`/collect?window_hours=${hours}`, { method: 'POST' }),
  jobs: () => req<any[]>('/jobs'),
  customers: () => req<any[]>('/customers'),
  createCustomer: (data: any) => req<any>('/customers', { method: 'POST', body: JSON.stringify(data) }),
  updateCustomer: (id: number, data: any) => req<any>(`/customers/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  deleteCustomer: (id: number) => req<any>(`/customers/${id}`, { method: 'DELETE' }),
  customerArticles: (id: number) => req<any[]>(`/customers/${id}/articles`),
  opportunities: (params: Record<string, string | boolean> = {}) => {
    const qs = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => { if (v) qs.set(k, String(v)) })
    return req<any[]>(`/opportunities?${qs}`)
  },
  createOpportunity: (data: any) => req<any>('/opportunities', { method: 'POST', body: JSON.stringify(data) }),
  updateOpportunity: (id: number, data: any) => req<any>(`/opportunities/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  deleteOpportunity: (id: number) => req<any>(`/opportunities/${id}`, { method: 'DELETE' }),
  bookmarkOpportunity: (id: number) => req<any>(`/opportunities/${id}/bookmark`, { method: 'POST' }),
  addEvidence: (id: number, data: any) => req<any>(`/opportunities/${id}/evidence`, { method: 'POST', body: JSON.stringify(data) }),
  startResearch: (articleId: string) => req<any>(`/research?article_id=${articleId}`, { method: 'POST' }),
  researchTasks: () => req<any[]>('/research/tasks'),
  researchTask: (id: number) => req<any>(`/research/tasks/${id}`),
  researchReports: () => req<any[]>('/research/reports'),
  researchReport: (id: number) => req<any>(`/research/reports/${id}`),
  briefings: () => req<any[]>('/briefings'),
  briefing: (date: string) => req<any>(`/briefings/${date}`),
  generateBriefing: () => req<any>('/briefings/generate', { method: 'POST' }),
  aiStatus: () => req<any>('/ai/status'),
  settings: () => req<Record<string, string>>('/settings'),
  putSettings: (data: Record<string, string>) => req<any>('/settings', { method: 'PUT', body: JSON.stringify(data) })
}

// 上海时间显示
export function fmtTime(iso: string | null, withDate = true): string {
  if (!iso) return '时间未确认'
  const d = new Date(iso)
  const opts: Intl.DateTimeFormatOptions = {
    timeZone: 'Asia/Shanghai',
    month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit', hour12: false
  }
  if (!withDate) { delete opts.month; delete opts.day }
  return d.toLocaleString('zh-CN', opts)
}

export function fmtDate(iso: string | null): string {
  if (!iso) return '—'
  return new Date(iso).toLocaleDateString('zh-CN', { timeZone: 'Asia/Shanghai' })
}

export function todayShanghai(): string {
  return new Date().toLocaleDateString('zh-CN', { timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit' }).replace(/\//g, '-')
}

export function scoreColor(score: number): string {
  if (score >= 90) return 'text-risk'
  if (score >= 75) return 'text-warn'
  if (score >= 60) return 'text-navy-500'
  return 'text-slate-400'
}

export function scoreBg(score: number): string {
  if (score >= 90) return 'bg-risk'
  if (score >= 75) return 'bg-warn'
  if (score >= 60) return 'bg-navy-500'
  return 'bg-slate-400'
}