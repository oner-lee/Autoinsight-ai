"""新闻入库服务：去重（规范化URL唯一约束 + 标题相似度）、事件聚合、分析、日志。
幂等：重复执行不会创建重复新闻。"""
import difflib
import re
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update, delete
from sqlalchemy.orm import Session

from ..models import Article, ArticleSource, ArticleCategory, ArticleEntity, AIAnalysisLog, Company, utcnow
from ..intelligence.provider import analyze_with_fallback
from ..intelligence.rule_engine import CATEGORY_NAMES
from .url_utils import normalize_url


def _norm_title(title: str) -> str:
    return re.sub(r"[\s\W_]+", "", title.lower())


def find_duplicate(db: Session, canonical_url: str, title: str) -> Article | None:
    existing = db.scalar(select(Article).where(Article.canonical_url == canonical_url))
    if existing:
        return existing
    # 标题相似度：近7天窗口内高相似标题视为同一报道
    norm = _norm_title(title)
    if len(norm) < 10:
        return None
    since = utcnow() - timedelta(days=7)
    recent = db.scalars(select(Article).where(Article.collected_at >= since)).all()
    for a in recent:
        ratio = difflib.SequenceMatcher(None, norm, _norm_title(a.title)).ratio()
        if ratio > 0.92:
            return a
    return None


def _aggregate_event(db: Session, article: Article, companies: list[str]):
    """同一事件多媒体聚合：共享主要企业 + 标题相似度>0.6 + 48小时窗口。"""
    if not companies:
        article.event_id = article.id
    else:
        since = utcnow() - timedelta(hours=48)
        candidates = db.scalars(
            select(Article).where(Article.collected_at >= since, Article.id != article.id)
        ).all()
        norm = _norm_title(article.title)
        best = None
        best_ratio = 0.0
        for a in candidates:
            shared = set(a.companies or []) & set(companies)
            if not shared:
                continue
            ratio = difflib.SequenceMatcher(None, norm, _norm_title(a.title)).ratio()
            if ratio > 0.6 and ratio > best_ratio:
                best, best_ratio = a, ratio
        article.event_id = best.event_id if best else article.id
    db.flush()
    exists = db.scalar(select(ArticleSource).where(
        ArticleSource.event_id == article.event_id, ArticleSource.article_id == article.id))
    if not exists:
        db.add(ArticleSource(event_id=article.event_id, article_id=article.id,
                             source_name=article.source_name, url=article.original_url,
                             published_at=article.published_at))


def save_article(db: Session, *, title: str, url: str, source_name: str = "", source_id: int | None = None,
                 author: str = "", published_at: datetime | None = None, feed_desc: str = "",
                 content_text: str = "", language: str = "zh", import_method: str = "RSS",
                 tags: list | None = None, user_note: str = "",
                 skip_relevance_filter: bool = False) -> tuple[Article | None, str]:
    """返回(article, status)。status: NEW/DUPLICATE/IRRELEVANT"""
    canonical = normalize_url(url) if url else f"manual://{uuid.uuid4().hex}"
    dup = find_duplicate(db, canonical, title)
    if dup:
        # 同一URL来自新来源时补充事件来源记录（按事件+URL判重，避免同文章多行违反唯一约束）
        if source_name and source_name != dup.source_name:
            exists = db.scalar(select(ArticleSource).where(
                ArticleSource.event_id == dup.event_id, ArticleSource.url == url))
            if not exists:
                db.add(ArticleSource(event_id=dup.event_id, article_id=dup.id,
                                     source_name=source_name, url=url, published_at=published_at))
                db.commit()
        return dup, "DUPLICATE"

    content_status = "FULL" if len(content_text or "") >= 200 else ("SUMMARY_ONLY" if feed_desc else "CONTENT_UNAVAILABLE")
    analysis, provider, err = analyze_with_fallback(title, content_text, feed_desc, source_name, import_method)

    if not skip_relevance_filter and not analysis["is_auto_related"] and not analysis["categories"]:
        return None, "IRRELEVANT"

    article = Article(
        id=uuid.uuid4().hex,
        title=title.strip()[:900],
        canonical_url=canonical,
        original_url=url or "",
        author=author,
        source_name=source_name,
        source_id=source_id,
        language=language,
        published_at=published_at,
        date_status="CONFIRMED" if published_at else "UNKNOWN_DATE",
        content_status=content_status,
        raw_summary=re.sub(r"<[^>]+>", "", feed_desc or "").strip()[:2000],
        content_text=content_text or "",
        summary=analysis["summary"],
        summary_method=analysis["summary_method"],
        categories=analysis["categories"],
        companies=analysis["companies"],
        customers=analysis["customers"],
        products=analysis["products"],
        technologies=analysis["technologies"],
        processes=analysis["processes"],
        investment_signals=analysis["investment_signals"],
        di_opportunities=analysis["di_opportunities"],
        score=analysis["score"],
        score_breakdown={**analysis["score_breakdown"],
                         **({"llm_insights": analysis["llm_insights"]} if analysis.get("llm_insights") else {})},
        credibility=analysis["credibility"],
        importance_label=analysis["importance_label"],
        analysis_status=provider,
        import_method=import_method,
        tags=tags or [],
        user_note=user_note,
    )
    db.add(article)
    db.flush()

    for code in analysis["categories"]:
        hits = analysis["category_hits"].get(code, {})
        db.add(ArticleCategory(article_id=article.id, category=code, matched_keywords=hits.get("keywords", [])))
    for name in analysis["companies"]:
        db.add(ArticleEntity(article_id=article.id, entity_type="COMPANY", entity_name=name,
                             evidence=analysis["customer_evidence"].get(name, ""), claim_type="CONFIRMED_FACT"))
    for p in analysis["processes"]:
        db.add(ArticleEntity(article_id=article.id, entity_type="PROCESS", entity_name=p,
                             evidence=analysis["process_evidence"].get(p, ""), claim_type="CONFIRMED_FACT"))
    for o in analysis["di_opportunities"]:
        db.add(ArticleEntity(article_id=article.id, entity_type="DI_OPPORTUNITY", entity_name=o["need"],
                             evidence=o["note"], claim_type="REASONABLE_INFERENCE"))
    # 企业库
    for name in analysis["companies"]:
        if not db.scalar(select(Company).where(Company.name == name)):
            db.add(Company(name=name))

    _aggregate_event(db, article, analysis["companies"])
    db.add(AIAnalysisLog(article_id=article.id, task_type="ANALYZE", provider=provider,
                         status="FALLBACK" if err else "OK", detail=err or analysis["importance_label"]))
    db.commit()
    return article, "NEW"


def delete_article_cascade(db: Session, article: Article):
    """删除文章及全部关联记录；事件主文章被删时重选组内主文章。"""
    from ..models import (Bookmark, ArticleCategory, Opportunity, ResearchTask, ResearchReport,
                          AIAnalysisLog)
    event_id = article.event_id
    db.execute(delete(Bookmark).where(Bookmark.article_id == article.id))
    db.execute(delete(ArticleSource).where(ArticleSource.article_id == article.id))
    db.execute(delete(ArticleCategory).where(ArticleCategory.article_id == article.id))
    db.execute(delete(ArticleEntity).where(ArticleEntity.article_id == article.id))
    db.execute(delete(AIAnalysisLog).where(AIAnalysisLog.article_id == article.id))
    db.execute(update(Opportunity).where(Opportunity.article_id == article.id).values(article_id=None))
    # 先删报告（含按task_id关联的），再删任务，避免FK约束
    db.execute(delete(ResearchReport).where(ResearchReport.article_id == article.id))
    task_ids = db.scalars(select(ResearchTask.id).where(ResearchTask.article_id == article.id)).all()
    if task_ids:
        db.execute(delete(ResearchReport).where(ResearchReport.task_id.in_(task_ids)))
    db.execute(delete(ResearchTask).where(ResearchTask.article_id == article.id))
    db.delete(article)
    db.flush()
    if event_id == article.id:
        # 组内还有其他文章：迁移事件归属到新主文章
        rest = db.scalars(select(Article).where(Article.event_id == event_id)
                          .order_by(Article.collected_at)).all()
        if rest:
            new_primary = rest[0]
            new_primary.event_id = new_primary.id
            for a in rest[1:]:
                a.event_id = new_primary.id
            db.execute(update(ArticleSource).where(ArticleSource.event_id == event_id)
                       .values(event_id=new_primary.id))
    db.commit()


def reanalyze_article(db: Session, article: Article) -> Article:
    analysis, provider, err = analyze_with_fallback(
        article.title, article.content_text, article.raw_summary, article.source_name, article.import_method)
    article.summary = analysis["summary"] or article.summary
    article.summary_method = analysis["summary_method"]
    article.categories = analysis["categories"]
    article.companies = analysis["companies"]
    article.customers = analysis["customers"]
    article.products = analysis["products"]
    article.technologies = analysis["technologies"]
    article.processes = analysis["processes"]
    article.investment_signals = analysis["investment_signals"]
    article.di_opportunities = analysis["di_opportunities"]
    article.score = analysis["score"]
    article.score_breakdown = {**analysis["score_breakdown"],
                               **({"llm_insights": analysis["llm_insights"]} if analysis.get("llm_insights") else {})}
    article.credibility = analysis["credibility"]
    article.importance_label = analysis["importance_label"]
    article.analysis_status = provider
    db.add(AIAnalysisLog(article_id=article.id, task_type="REANALYZE", provider=provider,
                         status="FALLBACK" if err else "OK", detail=err))
    db.commit()
    return article