export interface Article {
  id: string
  title: string
  url: string
  source_name: string
  author: string
  language: string
  published_at: string | null
  date_status: 'CONFIRMED' | 'UNKNOWN_DATE'
  collected_at: string
  content_status: 'FULL' | 'SUMMARY_ONLY' | 'CONTENT_UNAVAILABLE'
  summary: string
  summary_method: string
  categories: string[]
  category_names: string[]
  companies: string[]
  customers: string[]
  products: string[]
  technologies: string[]
  processes: string[]
  investment_signals: { signal: string; level: string; weight: number; reason: string }[]
  di_opportunities: { need: string; solutions: string[]; note: string; claim_type: string }[]
  score: number
  importance_label: string
  credibility: string
  analysis_status: string
  import_method: string
  bookmarked: boolean
  tags: string[]
  note: string
  event_id: string | null
  event_count?: number
  content_text?: string
  raw_summary?: string
  score_breakdown?: Record<string, ScoreItem | any>
  event_sources?: { source_name: string; url: string; published_at: string | null; article_id: string }[]
}

export interface ScoreItem {
  score: number
  max: number
  reasons: string[]
}

export interface Source {
  id: number
  source_name: string
  source_type: string
  account_id: string
  homepage_url: string
  feed_url: string
  category: string
  priority: number
  enabled: boolean
  last_checked_at: string | null
  last_success_at: string | null
  collection_method: string
  access_status: string
  language: string
  notes: string
}

export interface Customer {
  id: number
  name: string
  priority: number
  sector: string
  business_domain: string
  products: string[]
  factories: { name: string; source_url?: string; confirmed?: boolean }[]
  technologies: string[]
  processes: string[]
  existing_standards: string
  open_questions: string[]
  notes: string
  enabled: boolean
  aliases: string[]
}

export interface Opportunity {
  id: number
  name: string
  customer: string
  factory: string
  process: string
  stage: string
  article_id: string | null
  news_source: string
  automation_needs: string[]
  candidate_solutions: string[]
  suggested_action: string
  next_followup_date: string
  notes: string
  origin: string
  bookmarked: boolean
  created_at: string
  updated_at: string
  evidence?: { id: number; type: string; description: string; source_url: string; created_at: string }[]
}

export interface CollectionJob {
  id: number
  source_id: number | null
  source_name: string
  trigger: string
  started_at: string
  finished_at: string | null
  status: string
  fetched: number
  new: number
  duplicates: number
  failed: number
  error: string
  window_hours: number
}

export interface ResearchTaskInfo {
  id: number
  article_id: string
  article_title: string
  status: string
  progress: string
  provider: string
  error: string
  created_at: string
  report_id: number | null
}

export interface ResearchReport {
  id: number
  article_id: string
  title: string
  markdown: string
  references: { title: string; url: string }[]
  search_available: boolean
  provider: string
  created_at: string
}

export interface Stats {
  today_new: number
  today_high: number
  open_opportunities: number
  bookmarks: number
  customer_dynamic_7d: number
  total_articles: number
}

export interface Health {
  status: string
  server_time_shanghai: string
  article_count: number
  llm_configured: boolean
  search_configured: boolean
  intelligence_provider: string
  scheduler_enabled: boolean
  last_collection: CollectionJob | null
}

export const STAGES = [
  { code: 'INDUSTRY_SIGNAL', name: '行业信号', color: 'bg-slate-500' },
  { code: 'POTENTIAL_LEAD', name: '潜在线索', color: 'bg-navy-500' },
  { code: 'NEEDS_VERIFICATION', name: '待核实', color: 'bg-warn' },
  { code: 'CONFIRMED_PROJECT', name: '确认项目', color: 'bg-ok' },
  { code: 'FOLLOW_UP', name: '跟进中', color: 'bg-navy-600' },
  { code: 'CLOSED', name: '已关闭', color: 'bg-slate-400' }
]

export const CATEGORY_TABS = [
  { code: '', short: '全部' },
  { code: 'EDRIVE', short: '电驱' },
  { code: 'ICE', short: '传统动力' },
  { code: 'CV', short: '商用车' },
  { code: 'CHASSIS', short: '线控底盘' },
  { code: 'AXIAL', short: '轴向磁通' },
  { code: 'MFG', short: '制造工艺' },
  { code: 'DIGITAL', short: '工业AI' },
  { code: 'LOGISTICS', short: '智能物流' },
  { code: 'INVEST', short: '工厂投资' }
]