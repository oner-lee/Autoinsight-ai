"""每日情报简报（规则版，无需AI）与深度研究Agent（规则版+可选联网检索/LLM增强）。"""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from ..models import Article, DailyBriefing, ResearchTask, ResearchReport, Customer, utcnow
from ..intelligence.rule_engine import CATEGORY_NAMES, rule_engine
from ..config import settings, llm_configured, search_configured

SH = ZoneInfo("Asia/Shanghai")


def sh_date_str(dt: datetime | None = None) -> str:
    dt = dt or datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(SH).strftime("%Y-%m-%d")


def _fmt_time(dt: datetime | None) -> str:
    if not dt:
        return "时间未确认"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(SH).strftime("%m-%d %H:%M")


def generate_briefing(db: Session, date_str: str | None = None, force: bool = False) -> DailyBriefing:
    date_str = date_str or sh_date_str()
    existing = db.scalar(select(DailyBriefing).where(DailyBriefing.briefing_date == date_str))
    if existing and not force:
        return existing

    # 当日窗口（上海时间当日0点起），含UNKNOWN_DATE的当日采集文章
    day_start = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=SH).astimezone(timezone.utc)
    day_end = day_start + timedelta(days=1)
    articles = db.scalars(
        select(Article).where(
            ((Article.published_at >= day_start) & (Article.published_at < day_end))
            | ((Article.published_at == None) & (Article.collected_at >= day_start) & (Article.collected_at < day_end))  # noqa: E711
        ).order_by(Article.score.desc())
    ).all()
    # 不足5条时补充近3天高分文章（明确标注为近期）
    recent_extra = []
    if len(articles) < 5:
        recent_extra = db.scalars(
            select(Article).where(Article.collected_at >= utcnow() - timedelta(days=3),
                                  Article.id.notin_([a.id for a in articles] or [""]))
            .order_by(Article.score.desc()).limit(5 - len(articles))
        ).all()

    top5 = (list(articles) + list(recent_extra))[:5]
    high = [a for a in articles if a.score >= 75]
    opp_articles = [a for a in articles if a.di_opportunities]
    customer_hits = {}
    for a in articles:
        for c in a.customers:
            customer_hits.setdefault(c, []).append(a)

    lines = [f"# AutoInsight AI 每日汽车产业情报", f"", f"**日期：{date_str}（上海时间）**  ",
             f"当日新闻 {len(articles)} 条 | 重点新闻 {len(high)} 条 | 规则识别潜在机会 {len(opp_articles)} 条  ",
             f"> 分析基于规则引擎，机会为推断信号而非已确认项目。", ""]

    lines.append("## 一、今日最值得关注的5条新闻")
    if top5:
        for i, a in enumerate(top5, 1):
            lines.append(f"{i}. **[{a.title}]({a.original_url})** — {a.source_name} | {_fmt_time(a.published_at)} | {a.score}分 {a.importance_label}")
            if a.summary:
                lines.append(f"   {a.summary[:120]}")
    else:
        lines.append("今日暂无新闻。请检查新闻源状态或手动更新。")
    lines.append("")

    lines.append("## 二、动力总成行业重要动态")
    pt = [a for a in articles if set(a.categories) & {"EDRIVE", "ICE", "CV", "AXIAL"}][:6]
    for a in pt:
        lines.append(f"- [{a.title}]({a.original_url})（{a.source_name}，{a.score}分）")
    if not pt:
        lines.append("- 今日暂无动力总成相关动态。")
    lines.append("")

    lines.append("## 三、汽车制造技术趋势")
    mfg = [a for a in articles if set(a.categories) & {"MFG", "DIGITAL", "LOGISTICS", "CHASSIS"}][:6]
    for a in mfg:
        procs = "、".join(a.processes[:3])
        lines.append(f"- [{a.title}]({a.original_url})" + (f"（工艺：{procs}）" if procs else ""))
    if not mfg:
        lines.append("- 今日暂无制造工艺/数字化相关动态。")
    lines.append("")

    lines.append("## 四、重点客户动态")
    if customer_hits:
        for c, arts in sorted(customer_hits.items(), key=lambda x: -max(a.score for a in x[1])):
            lines.append(f"### {c}")
            for a in arts[:3]:
                lines.append(f"- [{a.title}]({a.original_url})（{a.score}分 {a.importance_label}）")
    else:
        lines.append("今日暂无观察客户直接相关新闻。")
    lines.append("")

    lines.append("## 五、潜在DI业务机会（规则推断，待核实）")
    if opp_articles:
        for a in opp_articles[:6]:
            needs = "；".join(o["need"] for o in a.di_opportunities[:2])
            lines.append(f"- **{a.customers[0] if a.customers else (a.companies[0] if a.companies else '行业')}**：{needs} ← [{a.title}]({a.original_url})")
    else:
        lines.append("- 今日未识别到明确的DI机会信号。")
    lines.append("")

    lines.append("## 六、值得进一步研究的主题")
    research_topics = [a for a in articles if a.score >= 60 and (a.investment_signals or a.customers)][:4]
    for a in research_topics:
        sigs = "、".join(s["signal"] for s in a.investment_signals[:3])
        lines.append(f"- {a.title}（信号：{sigs or '客户动态'}）→ 建议使用【深度研究】")
    if not research_topics:
        lines.append("- 暂无高优先级研究主题。")
    lines.append("")
    lines.append(f"---")
    lines.append(f"生成时间：{datetime.now(SH).strftime('%Y-%m-%d %H:%M')} | 引擎：规则分析（无AI依赖）")

    md = "\n".join(lines)
    stats = {"total": len(articles), "high": len(high), "opportunities": len(opp_articles),
             "customers": list(customer_hits.keys())}
    if existing:
        existing.markdown = md
        existing.top_article_ids = [a.id for a in top5]
        existing.stats = stats
        db.commit()
        return existing
    b = DailyBriefing(briefing_date=date_str, markdown=md, top_article_ids=[a.id for a in top5],
                      stats=stats, provider="RULE")
    db.add(b)
    db.commit()
    return b


# ---------------- 深度研究 ----------------

def _search_web(query: str, count: int = 8) -> list[dict]:
    """通过配置的搜索API检索公开来源。未配置时返回空并声明受限。"""
    if not search_configured():
        return []
    import httpx
    resp = httpx.get(
        settings.search_api_base,
        params={"q": query, "count": count},
        headers={"X-Subscription-Token": settings.search_api_key, "Accept": "application/json"},
        timeout=20,
    )
    resp.raise_for_status()
    data = resp.json()
    results = []
    for r in (data.get("web", {}).get("results", []) or data.get("results", []))[:count]:
        results.append({"title": r.get("title", ""), "url": r.get("url", ""), "snippet": r.get("description", r.get("snippet", ""))})
    return results


def run_research(db: Session, task: ResearchTask):
    """后台执行研究任务。规则版七步流程；联网检索/LLM为可选增强。"""
    article = db.get(Article, task.article_id)
    if not article:
        task.status = "FAILED"
        task.error = "文章不存在"
        db.commit()
        return
    task.status = "RUNNING"
    steps = []

    def step(msg):
        steps.append({"time": utcnow().isoformat(), "step": msg})
        task.steps_log = list(steps)
        task.progress = msg
        db.commit()

    try:
        step("1/7 提取企业、产品、工厂与项目线索")
        analysis = rule_engine.analyze(article.title, article.content_text or article.raw_summary, article.source_name)
        companies = analysis["companies"]
        customers = analysis["customers"]

        step("2/7 检索更多公开来源")
        search_results = []
        search_errors = []
        search_available = search_configured()
        if search_available:
            queries = []
            main_entity = customers[0] if customers else (companies[0] if companies else "")
            if main_entity:
                queries.append(f"{main_entity} 工厂 投资 项目 公告")
                queries.append(f"{main_entity} 招标 产线 设备")
            for q in queries[:2]:
                try:
                    search_results.extend(_search_web(q))
                except Exception as e:
                    search_errors.append(f"{type(e).__name__}: {str(e)[:100]}")
            step(f"3/7 检索完成：{len(search_results)}条公开结果" + (f"（{len(search_errors)}次失败）" if search_errors else ""))
        else:
            step("3/7 联网搜索服务未配置——研究受限，仅基于本文与库内关联信息")

        step("4/7 交叉验证：查找库内同一事件的其他报道")
        from ..models import ArticleSource
        related_sources = db.scalars(select(ArticleSource).where(ArticleSource.event_id == article.event_id)).all()
        related_articles = []
        if companies:
            since = utcnow() - timedelta(days=30)
            candidates = db.scalars(select(Article).where(Article.collected_at >= since, Article.id != article.id)).all()
            for a in candidates:
                if set(a.companies or []) & set(companies) and a.id not in [r.article_id for r in related_sources]:
                    related_articles.append(a)
            related_articles = sorted(related_articles, key=lambda a: -a.score)[:5]

        step("5/7 分析制造工艺与设备需求")
        processes = analysis["processes"]
        signals = analysis["investment_signals"]

        step("6/7 映射潜在DI业务机会")
        di = analysis["di_opportunities"]

        step("7/7 生成研究报告与客户拜访问题")
        customer = db.scalar(select(Customer).where(Customer.name == customers[0])) if customers else None

        refs = [{"title": f"{article.source_name}（原文）", "url": article.original_url}]
        refs += [{"title": f"{s.source_name}（同事件报道）", "url": s.url} for s in related_sources if s.article_id != article.id]
        refs += [{"title": f"{a.source_name}: {a.title[:50]}", "url": a.original_url} for a in related_articles]
        refs += [{"title": r["title"][:80], "url": r["url"]} for r in search_results]

        md = _build_report_md(article, analysis, customer, related_sources, related_articles,
                              search_results, search_available, search_errors)

        # 可选LLM增强
        provider = "RULE"
        if llm_configured():
            try:
                from ..intelligence.provider import LLMProvider
                llm_md = LLMProvider().research_report(
                    {"title": article.title, "source": article.source_name, "url": article.original_url,
                     "content": (article.content_text or article.raw_summary)[:5000],
                     "analysis": {"companies": companies, "processes": processes,
                                  "signals": [s["signal"] for s in signals], "di": di}},
                    search_results)
                md = llm_md + "\n\n---\n## 附：规则引擎结构化分析\n" + md
                provider = "LLM"
            except Exception as e:
                md += f"\n\n> LLM增强失败已回退规则版：{type(e).__name__}"

        report = ResearchReport(task_id=task.id, article_id=article.id,
                                title=f"深度研究报告：{article.title[:80]}", markdown=md,
                                sections={"companies": companies, "processes": processes,
                                          "signals": signals, "di_opportunities": di},
                                references=refs, search_available=search_available, provider=provider)
        db.add(report)
        task.status = "LIMITED" if not search_available else "DONE"
        task.provider = provider
        task.progress = "完成" + ("（研究受限：无联网检索）" if not search_available else "")
        db.commit()
    except Exception as e:
        task.status = "FAILED"
        task.error = f"{type(e).__name__}: {str(e)[:300]}"
        db.commit()


def _build_report_md(article, analysis, customer, related_sources, related_articles,
                     search_results, search_available, search_errors) -> str:
    companies = analysis["companies"]
    customers = analysis["customers"]
    signals = analysis["investment_signals"]
    processes = analysis["processes"]
    di = analysis["di_opportunities"]

    L = [f"# 行业事件深度研究报告", "",
         f"**事件：{article.title}**  ",
         f"来源：{article.source_name} | 发布时间：{_fmt_time(article.published_at)}{'（未确认）' if article.date_status == 'UNKNOWN_DATE' else ''}  ",
         f"原文：{article.original_url}  ",
         f"分析引擎：规则分析（无AI依赖）| 联网检索：{'可用' if search_available else '**未配置——本报告研究受限，未使用任何虚构检索结果**'}", ""]

    L += ["## 一、事件概况", article.summary or article.raw_summary or "（正文不可用，仅有标题与来源信息）", ""]

    L += ["## 二、已确认事实（CONFIRMED_FACT，均出自原文）"]
    facts_found = False
    for s in signals:
        ev = analysis["signal_evidence"].get(s["signal"], "")
        if ev:
            L.append(f"- 投资信号「{s['signal']}」：原文片段“{ev}”（[来源]({article.original_url})）")
            facts_found = True
    for c in customers:
        ev = analysis["customer_evidence"].get(c, "")
        if ev:
            L.append(f"- 涉及观察客户「{c}」：原文片段“{ev}”（[来源]({article.original_url})）")
            facts_found = True
    if not facts_found:
        L.append("- 原文中未提取到可结构化的投资/客户事实，请以原文为准。")
    L.append("")

    L += ["## 三、企业与项目背景"]
    if companies:
        L.append(f"- 识别到的企业：{'、'.join(companies)}")
    if customer:
        L.append(f"- 客户档案：{customer.name} — {customer.business_domain}")
        if customer.existing_standards:
            L.append(f"- **客户现有标准体系：{customer.existing_standards}**")
        if customer.products:
            L.append(f"- 主要产品：{'、'.join(customer.products)}")
        if customer.factories:
            for f in customer.factories:
                L.append(f"- 已记录工厂：{f.get('name', '')}（{'已确认' if f.get('confirmed') else '待核实'}，来源：{f.get('source_url', '用户提供')}）")
        else:
            L.append("- 系统内暂无已确认工厂记录（不自动生成，需用户核实补充）。")
    if not companies:
        L.append("- 未识别到明确企业主体。")
    L.append("")

    L += ["## 四、可能涉及的制造工艺（REASONABLE_INFERENCE）"]
    if processes:
        for p in processes:
            ev = analysis["process_evidence"].get(p, "")
            L.append(f"- **{p}**" + (f"：原文依据“{ev}”" if ev else ""))
    else:
        L.append("- 原文未直接提及制造工艺；需结合客户产品进一步判断。")
    L.append("")

    L += ["## 五、潜在设备投资（推断，未确认）"]
    if signals:
        for s in signals:
            L.append(f"- {s['signal']}（{s['level']}）：{s['reason']}")
        L.append("- ⚠️ 投资金额/产能/时间/地点等关键数据未在原文确认的部分，均需通过官方公告或客户沟通核实。")
    else:
        L.append("- 未识别到明确投资信号。本事件当前更接近行业动态而非项目线索。")
    L.append("")

    L += ["## 六、可能的西门子DI机会（候选方案，非确认适用性）"]
    if di:
        for o in di:
            L.append(f"### {o['need']}")
            L.append(f"- 候选方案：{'、'.join(o['solutions'])}")
            L.append(f"- {o['note']}")
    else:
        L.append("- 当前证据不足以映射具体方案。建议先核实项目真实性。")
    L.append("")

    L += ["## 七、关键设备商与合作伙伴"]
    L.append("- 原文未明确设备供应商信息。建议关注：产线集成商（机加工/装配）、机器人供应商、测试设备商。具体名单需项目核实后补充。")
    L.append("")

    L += ["## 八、尚未确认的信息（UNVERIFIED_HYPOTHESIS）"]
    L.append("- 项目是否已立项/预算是否批准")
    L.append("- 具体工厂位置与产线数量")
    L.append("- 设备采购时间表与招标方式")
    L.append("- 客户自动化标准（SICAR/Transline/自定义）")
    if article.date_status == "UNKNOWN_DATE":
        L.append("- 新闻真实发布时间未确认（UNKNOWN_DATE）")
    if article.content_status == "CONTENT_UNAVAILABLE":
        L.append("- 正文不可用（CONTENT_UNAVAILABLE），以上分析仅基于标题/描述，置信度低")
    L.append("")

    L += ["## 九、建议的客户拜访问题（RECOMMENDATION）"]
    main_c = customers[0] if customers else (companies[0] if companies else "该客户")
    L += [f"1. {main_c}近期是否有新建/扩建产线计划？项目处于什么阶段（规划/立项/招标）？",
          "2. 新产线的自动化标准沿用现有体系还是重新选型？决策链是谁？",
          "3. 关键工艺（机加工/装配/测试）设备是整线打包还是分标段采购？",
          "4. 现有产线是否有数字化改造（数据采集/OEE/预测性维护）预算？",
          "5. 项目时间表：设计冻结、设备进场、SOP分别在什么时候？"]
    if customer and customer.existing_standards:
        L.append(f"6. 现有标准（{customer.existing_standards[:40]}…）在新项目中是否延续？有无升级痛点？")
    L.append("")

    L += ["## 十、下一步行动建议"]
    if signals:
        L.append("- 将本事件转化为机会卡片（状态：NEEDS_VERIFICATION），一周内通过客户渠道核实项目阶段。")
    else:
        L.append("- 保持行业观察，暂不投入销售资源；关注后续官方公告。")
    L.append("")

    L += ["## 十一、参考来源"]
    L.append(f"1. [{article.source_name}（原文）]({article.original_url})")
    idx = 2
    for s in related_sources:
        if s.article_id != article.id:
            L.append(f"{idx}. [{s.source_name}（同事件报道）]({s.url})")
            idx += 1
    for a in related_articles:
        L.append(f"{idx}. [{a.source_name}: {a.title[:60]}]({a.original_url})（库内关联）")
        idx += 1
    for r in search_results:
        L.append(f"{idx}. [{r['title'][:70]}]({r['url']})（联网检索）")
        idx += 1
    if not search_available:
        L.append("")
        L.append("> **研究受限声明**：联网搜索服务未配置（需在后端.env配置SEARCH_API_KEY/SEARCH_API_BASE）。本报告未使用任何虚构的搜索结果。")
    if search_errors:
        L.append(f"> 检索失败记录：{'; '.join(search_errors)}")
    return "\n".join(L)