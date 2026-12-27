import { useEffect, useState } from 'react'
import { useLocation, useNavigate, useParams } from 'react-router-dom'
import { STAGES } from '../types'
import { api } from '../api'
import { PageHeader } from '../components/ArticleCard'

export default function OpportunityEdit() {
  const nav = useNavigate()
  const { id } = useParams()
  const location = useLocation() as any
  const article = location.state?.article
  const existing = location.state?.opp

  const [form, setForm] = useState<any>({
    name: '', customer: '', factory: '', process: '', stage: 'INDUSTRY_SIGNAL',
    article_id: null, automation_needs: '', candidate_solutions: '', suggested_action: '',
    next_followup_date: '', notes: '', origin: 'USER_CONFIRMED'
  })
  const [msg, setMsg] = useState('')
  const [busy, setBusy] = useState(false)
  const [evidenceDesc, setEvidenceDesc] = useState('')
  const [evidenceUrl, setEvidenceUrl] = useState('')
  const [opp, setOpp] = useState<any>(existing || null)

  useEffect(() => {
    if (existing) {
      setForm({
        ...existing,
        automation_needs: (existing.automation_needs || []).join(', '),
        candidate_solutions: (existing.candidate_solutions || []).join(', ')
      })
    } else if (article) {
      setForm((f: any) => ({
        ...f,
        name: article.title.slice(0, 100),
        customer: article.customers[0] || article.companies[0] || '',
        process: article.processes[0] || '',
        article_id: article.id,
        stage: article.investment_signals.length > 0 ? 'NEEDS_VERIFICATION' : 'INDUSTRY_SIGNAL',
        automation_needs: article.di_opportunities.map((o: any) => o.need).join(', '),
        candidate_solutions: [...new Set(article.di_opportunities.flatMap((o: any) => o.solutions))].join(', '),
        suggested_action: article.investment_signals.length > 0 ? '通过客户渠道核实项目阶段与采购计划' : '保持行业观察',
        origin: 'AI_INFERENCE',
        notes: `来源新闻：${article.source_name}`
      }))
    }
  }, [])

  const save = async () => {
    if (!form.name.trim()) { setMsg('请输入机会名称'); return }
    setBusy(true); setMsg('')
    const payload = {
      ...form,
      automation_needs: String(form.automation_needs).split(/[,，]/).map((s: string) => s.trim()).filter(Boolean),
      candidate_solutions: String(form.candidate_solutions).split(/[,，]/).map((s: string) => s.trim()).filter(Boolean)
    }
    delete payload.evidence; delete payload.created_at; delete payload.updated_at
    delete payload.bookmarked; delete payload.news_source; delete payload.id
    try {
      if (id) await api.updateOpportunity(Number(id), payload)
      else await api.createOpportunity(payload)
      nav('/opportunities')
    } catch (e: any) { setMsg(e.message) }
    setBusy(false)
  }

  const addEvidence = async () => {
    if (!opp || !evidenceDesc.trim()) return
    const updated = await api.addEvidence(opp.id, {
      evidence_type: 'USER_CONFIRMED', description: evidenceDesc, source_url: evidenceUrl
    })
    setOpp(updated); setEvidenceDesc(''); setEvidenceUrl('')
  }

  const remove = async () => {
    if (!id || !confirm('删除该机会？')) return
    await api.deleteOpportunity(Number(id))
    nav('/opportunities')
  }

  const set = (k: string) => (e: any) => setForm({ ...form, [k]: e.target.value })

  return (
    <div>
      <PageHeader title={id ? '编辑机会' : '新建机会'} back="/opportunities" />
      <div className="space-y-3 px-3 pt-3">
        <div className="card space-y-2.5 p-3">
          <label className="block text-xs font-medium text-slate-500">机会名称 *</label>
          <input className="input" value={form.name} onChange={set('name')} />
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block text-xs font-medium text-slate-500">客户</label>
              <input className="input" value={form.customer} onChange={set('customer')} />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-500">工厂</label>
              <input className="input" value={form.factory} onChange={set('factory')} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-2">
            <div>
              <label className="block text-xs font-medium text-slate-500">制造工艺</label>
              <input className="input" value={form.process} onChange={set('process')} />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-500">项目阶段</label>
              <select className="input" value={form.stage} onChange={set('stage')}>
                {STAGES.map(s => <option key={s.code} value={s.code}>{s.name}</option>)}
              </select>
            </div>
          </div>
          <label className="block text-xs font-medium text-slate-500">潜在自动化需求（逗号分隔）</label>
          <input className="input" value={form.automation_needs} onChange={set('automation_needs')} />
          <label className="block text-xs font-medium text-slate-500">候选技术方案（逗号分隔，非确认适用性）</label>
          <input className="input" value={form.candidate_solutions} onChange={set('candidate_solutions')} />
          <label className="block text-xs font-medium text-slate-500">建议行动</label>
          <textarea className="input min-h-[60px]" value={form.suggested_action} onChange={set('suggested_action')} />
          <label className="block text-xs font-medium text-slate-500">下次跟进日期</label>
          <input className="input" type="date" value={form.next_followup_date} onChange={set('next_followup_date')} />
          <label className="block text-xs font-medium text-slate-500">备注</label>
          <textarea className="input min-h-[60px]" value={form.notes} onChange={set('notes')} />
          <button onClick={save} disabled={busy} className="btn-primary w-full">{busy ? '保存中…' : '保存机会'}</button>
          {id && <button onClick={remove} className="btn-outline w-full !text-risk">删除机会</button>}
          {msg && <p className="text-xs text-warn">{msg}</p>}
        </div>

        {opp && (
          <div className="card p-3">
            <h2 className="text-sm font-bold">证据记录（区分媒体/AI推断/用户确认）</h2>
            <div className="mt-2 space-y-1.5">
              {(opp.evidence || []).map((e: any) => (
                <p key={e.id} className="text-xs break-words">
                  <span className={e.type === 'USER_CONFIRMED' ? 'text-ok' : e.type === 'AI_INFERENCE' ? 'text-warn' : ''}>
                    [{e.type === 'USER_CONFIRMED' ? '用户确认' : e.type === 'AI_INFERENCE' ? 'AI推断' : '媒体新闻'}]
                  </span> {e.description}
                  {e.source_url && <a className="ml-1 text-navy-500 underline" href={e.source_url} target="_blank" rel="noopener noreferrer">来源</a>}
                </p>
              ))}
            </div>
            <div className="mt-2 space-y-1.5">
              <input className="input" placeholder="补充证据描述（记录为用户确认）" value={evidenceDesc} onChange={e => setEvidenceDesc(e.target.value)} />
              <div className="flex gap-2">
                <input className="input flex-1" placeholder="来源URL（可选）" value={evidenceUrl} onChange={e => setEvidenceUrl(e.target.value)} />
                <button onClick={addEvidence} className="btn-primary text-xs">添加</button>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}