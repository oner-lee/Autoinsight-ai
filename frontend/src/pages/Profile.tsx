import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, fmtTime, STATIC_MODE } from '../api'
import { PageHeader } from '../components/ArticleCard'

export default function Profile() {
  const [health, setHealth] = useState<any>(null)
  const [ai, setAi] = useState<any>(null)
  const [dark, setDark] = useState(document.documentElement.classList.contains('dark'))
  const [installPrompt, setInstallPrompt] = useState<any>(null)

  useEffect(() => {
    api.health().then(setHealth).catch(() => {})
    api.aiStatus().then(setAi).catch(() => {})
    const handler = (e: Event) => { e.preventDefault(); setInstallPrompt(e) }
    window.addEventListener('beforeinstallprompt', handler)
    return () => window.removeEventListener('beforeinstallprompt', handler)
  }, [])

  const toggleDark = () => {
    const next = !dark
    setDark(next)
    document.documentElement.classList.toggle('dark', next)
    localStorage.setItem('ai-theme', next ? 'dark' : 'light')
  }

  const install = async () => {
    if (installPrompt) {
      installPrompt.prompt()
      setInstallPrompt(null)
    }
  }

  const links = [
    { to: '/customers', label: '客户观察清单', desc: '149家头部企业 · 档案与动态' },
    { to: '/sources', label: '来源管理', desc: '新闻源 · 公众号观察清单 · 采集日志' },
    { to: '/research', label: '深度研究', desc: '研究任务进度与历史报告' },
    { to: '/briefings', label: '每日情报简报', desc: '历史简报 · 复制与导出' },
    ...(STATIC_MODE ? [] : [{ to: '/import', label: '导入新闻', desc: 'URL粘贴 · 手动正文 · 公众号文章' }])
  ]

  return (
    <div>
      <PageHeader title="我的" />
      <div className="space-y-3 px-3 pt-3">
        <div className="card p-3">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm font-bold">深色模式</p>
              <p className="text-xs text-slate-400">工业深蓝主题</p>
            </div>
            <button onClick={toggleDark}
              className={`h-7 w-12 rounded-full p-0.5 transition-colors ${dark ? 'bg-navy-500' : 'bg-slate-300'}`}>
              <span className={`block h-6 w-6 rounded-full bg-white transition-transform ${dark ? 'translate-x-5' : ''}`} />
            </button>
          </div>
        </div>

        <div className="card p-3">
          <p className="text-sm font-bold">安装到主屏幕</p>
          {installPrompt ? (
            <button onClick={install} className="btn-primary mt-2 w-full text-xs">安装 AutoInsight AI</button>
          ) : (
            <p className="mt-1 text-xs leading-5 text-slate-500 dark:text-slate-400">
              iPhone Safari：点击底部分享按钮 → 「添加到主屏幕」。<br />
              Android Chrome：菜单 → 「安装应用」或「添加到主屏幕」。<br />
              安装后可离线阅读已缓存新闻。
            </p>
          )}
        </div>

        <div className="card divide-y divide-slate-100 dark:divide-navy-700">
          {links.map(l => (
            <Link key={l.to} to={l.to} className="flex items-center justify-between px-3 py-3">
              <div>
                <p className="text-sm font-medium">{l.label}</p>
                <p className="text-[11px] text-slate-400">{l.desc}</p>
              </div>
              <svg className="h-4 w-4 text-slate-300" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
                <path strokeLinecap="round" strokeLinejoin="round" d="M9 5l7 7-7 7" />
              </svg>
            </Link>
          ))}
        </div>

        <div className="card p-3">
          <p className="text-sm font-bold">AI 服务状态</p>
          <p className={`mt-1 text-xs leading-5 ${ai?.llm_configured ? 'text-ok' : 'text-slate-500 dark:text-slate-400'}`}>
            {ai ? ai.message : '加载中…'}
          </p>
          {ai?.llm_configured && (
            <p className="mt-1 text-[11px] text-slate-400">模型：{ai.model} · Key：{ai.api_key_masked}</p>
          )}
          <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
            联网检索：{ai?.search_configured ? '已配置（深度研究可全网检索）' : '未配置（深度研究受限，报告将明确标注）'}
          </p>
          <p className="mt-2 text-[11px] leading-4 text-slate-400">
            AI为可选增强：在服务器 backend/.env 配置 LLM_API_BASE / LLM_API_KEY / LLM_MODEL 后重启生效。密钥仅保存在后端，前端永不显示完整Key。未配置时规则引擎承担全部分析。
          </p>
        </div>

        <div className="card p-3">
          <p className="text-sm font-bold">系统状态</p>
          {health ? (
            <div className="mt-1.5 space-y-1 text-xs text-slate-500 dark:text-slate-400">
              <p>后端：<span className="text-ok">{STATIC_MODE ? '静态快照' : '正常'}</span> · 库内新闻 {health.article_count} 条</p>
              <p>分析引擎：{health.intelligence_provider === 'RULE' ? '规则引擎（无AI依赖）' : 'LLM增强 + 规则底座'}</p>
              <p>定时采集：{STATIC_MODE ? '云端每日自动采集（GitHub Actions）' : health.scheduler_enabled ? '每天 07:30（上海时间）' : '已关闭'}</p>
              {health.last_collection && (
                <p>最近采集：{fmtTime(health.last_collection.finished_at || health.last_collection.started_at)} · {health.last_collection.source_name} · {health.last_collection.status}</p>
              )}
            </div>
          ) : <p className="mt-1 text-xs text-warn">后端不可达（离线模式使用缓存）</p>}
        </div>
        <p className="pb-2 text-center text-[11px] text-slate-400">AutoInsight AI v1.0 · Offline-AI First 架构</p>
      </div>
    </div>
  )
}