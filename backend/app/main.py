"""AutoInsight AI 后端 API。Offline-AI / API-Free First：全部核心功能不依赖大模型。"""
import csv
import io
import logging
import threading
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import FastAPI, Depends, HTTPException, BackgroundTasks, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import PlainTextResponse, FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select, func, or_, delete
from sqlalchemy.orm import Session

from .config import settings, llm_configured, search_configured
from .database import Base, engine, get_db, SessionLocal, ensure_new_columns
from .models import (
    Source, Article, ArticleSource, ArticleCategory, ArticleEntity, Customer, CustomerAlias,
    Opportunity, OpportunityEvidence, ResearchTask, ResearchReport, DailyBriefing,
    Bookmark, UserSetting, CollectionJob, AIAnalysisLog, utcnow,
)
from .seed import seed_sources, seed_customers
from .collectors.rss_collector import collect_source, collect_all
from .collectors.article_service import save_article, reanalyze_article
from .collectors.web_extractor import fetch_and_extract
from .collectors.url_utils import date_from_url
from .intelligence.rule_engine import CATEGORY_NAMES, CATEGORY_SHORT, CUST_KB
from .services.briefing_research import generate_briefing, run_research, sh_date_str

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
log = logging.getLogger("autoinsight")
SH = ZoneInfo("Asia/Shanghai")

scheduler = None
_collect_lock = threading.Lock()


def _scheduled_daily():
    """每日07:30上海时间：采集(24h窗口) + 生成简报。幂等。"""
    if not _collect_lock.acquire(blocking=False):
        log.info("scheduled job skipped: collection already running")
        return
    try:
        with SessionLocal() as db:
            jobs = collect_all(db, window_hours=24, trigger="SCHEDULED")
            log.info("scheduled collection done: %s", [(j.source_name, j.status, j.new_count) for j in jobs])
            generate_briefing(db)
    except Exception:
        log.exception("scheduled job failed")
    finally:
        _collect_lock.release()


@asynccontextmanager
async def lifespan(app: FastAPI):
    global scheduler
    Base.metadata.create_all(engine)
    ensure_new_columns()
    with SessionLocal() as db:
        seed_sources(db)
        seed_customers(db)
    if settings.scheduler_enabled:
        # 端口占用锁：同机多实例时仅一个实例执行定时任务，避免重复采集
        import socket
        lock_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            lock_sock.bind(("127.0.0.1", settings.port + 1000))
            lock_sock.listen(1)
            app.state.scheduler_lock = lock_sock
        except OSError:
            log.info("scheduler lock port busy: another instance owns scheduling, skip")
            yield
            return
        from apscheduler.schedulers.background import BackgroundScheduler
        from apscheduler.triggers.cron import CronTrigger
        scheduler = BackgroundScheduler(timezone=SH)
        scheduler.add_job(_scheduled_daily, CronTrigger(hour=7, minute=30, timezone=SH),
                          id="daily_collect", coalesce=True, max_instances=1, misfire_grace_time=3600)
        scheduler.start()
        log.info("scheduler started: daily 07:30 Asia/Shanghai")
        if settings.collect_on_startup:
            # 云端首次部署/长时间停机后：启动5秒后补采一次，快速有数据
            from datetime import datetime as _dt
            scheduler.add_job(_scheduled_daily, "date",
                              run_date=_dt.now(SH) + timedelta(seconds=5),
                              id="startup_collect", coalesce=True, max_instances=1)
            log.info("startup collect scheduled in 5s")
    yield
    if scheduler:
        scheduler.shutdown(wait=False)


app = FastAPI(title="AutoInsight AI", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


# ---------------- Schemas ----------------
class ImportUrlReq(BaseModel):
    url: str
    source_name: str = ""
    tags: list[str] = []
    note: str = ""


class ImportTextReq(BaseModel):
    title: str
    content: str = ""
    url: str = ""
    source_name: str = "手动导入"
    author: str = ""
    published_at: str = ""  # ISO格式，可空
    tags: list[str] = []
    note: str = ""


class SourceReq(BaseModel):
    source_name: str
    source_type: str = "RSS"
    feed_url: str = ""
    homepage_url: str = ""
    account_id: str = ""
    category: str = ""
    priority: int = 3
    enabled: bool = True
    collection_method: str = "RSS"
    language: str = "zh"
    notes: str = ""


class CustomerReq(BaseModel):
    name: str
    priority: int = 3
    sector: str = ""
    business_domain: str = ""
    products: list[str] = []
    factories: list[dict] = []
    technologies: list[str] = []
    processes: list[str] = []
    existing_standards: str = ""
    notes: str = ""
    aliases: list[str] = []


class OpportunityReq(BaseModel):
    name: str
    customer: str = ""
    factory: str = ""
    process: str = ""
    stage: str = "INDUSTRY_SIGNAL"
    article_id: str | None = None
    automation_needs: list[str] = []
    candidate_solutions: list[str] = []
    suggested_action: str = ""
    next_followup_date: str = ""
    notes: str = ""
    origin: str = "USER_CONFIRMED"


class EvidenceReq(BaseModel):
    evidence_type: str = "USER_CONFIRMED"
    description: str
    source_url: str = ""


def iso(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


def article_dict(a: Article, full: bool = False, db: Session | None = None) -> dict:
    d = {
        "id": a.id, "title": a.title, "url": a.original_url, "source_name": a.source_name,
        "author": a.author, "language": a.language,
        "published_at": iso(a.published_at), "date_status": a.date_status,
        "collected_at": iso(a.collected_at), "content_status": a.content_status,
        "summary": a.summary, "summary_method": a.summary_method,
        "categories": a.categories, "category_names": [CATEGORY_SHORT.get(c, c) for c in a.categories],
        "companies": a.companies, "customers": a.customers, "products": a.products,
        "technologies": a.technologies, "processes": a.processes,
        "investment_signals": a.investment_signals, "di_opportunities": a.di_opportunities,
        "score": a.score, "importance_label": a.importance_label, "credibility": a.credibility,
        "analysis_status": a.analysis_status, "import_method": a.import_method,
        "bookmarked": a.bookmarked, "tags": a.tags, "note": a.user_note, "event_id": a.event_id,
    }
    if full:
        d["content_text"] = a.content_text
        d["raw_summary"] = a.raw_summary
        d["score_breakdown"] = a.score_breakdown
        if db is not None and a.event_id:
            sources = db.scalars(select(ArticleSource).where(ArticleSource.event_id == a.event_id)).all()
            d["event_sources"] = [{"source_name": s.source_name, "url": s.url,
                                   "published_at": iso(s.published_at), "article_id": s.article_id} for s in sources]
    return d


def source_dict(s: Source) -> dict:
    return {"id": s.id, "source_name": s.source_name, "source_type": s.source_type,
            "account_id": s.account_id, "homepage_url": s.homepage_url, "feed_url": s.feed_url,
            "category": s.category, "priority": s.priority, "enabled": s.enabled,
            "last_checked_at": iso(s.last_checked_at), "last_success_at": iso(s.last_success_at),
            "collection_method": s.collection_method, "access_status": s.access_status,
            "language": s.language, "notes": s.notes}


def job_dict(j: CollectionJob) -> dict:
    return {"id": j.id, "source_id": j.source_id, "source_name": j.source_name, "trigger": j.trigger,
            "started_at": iso(j.started_at), "finished_at": iso(j.finished_at), "status": j.status,
            "fetched": j.fetched_count, "new": j.new_count, "duplicates": j.duplicate_count,
            "failed": j.failed_count, "error": j.error_message, "window_hours": j.window_hours}


def customer_dict(c: Customer, db: Session) -> dict:
    aliases = db.scalars(select(CustomerAlias).where(CustomerAlias.customer_id == c.id)).all()
    return {"id": c.id, "name": c.name, "priority": c.priority, "sector": c.sector, "business_domain": c.business_domain,
            "products": c.products, "factories": c.factories, "technologies": c.technologies,
            "processes": c.processes, "existing_standards": c.existing_standards,
            "open_questions": c.open_questions, "notes": c.notes, "enabled": c.enabled,
            "aliases": [a.alias for a in aliases]}


def opp_dict(o: Opportunity, db: Session | None = None) -> dict:
    d = {"id": o.id, "name": o.name, "customer": o.customer, "factory": o.factory, "process": o.process,
         "stage": o.stage, "article_id": o.article_id, "news_source": o.news_source,
         "automation_needs": o.automation_needs, "candidate_solutions": o.candidate_solutions,
         "suggested_action": o.suggested_action, "next_followup_date": o.next_followup_date,
         "notes": o.notes, "origin": o.origin, "bookmarked": o.bookmarked,
         "created_at": iso(o.created_at), "updated_at": iso(o.updated_at)}
    if db is not None:
        ev = db.scalars(select(OpportunityEvidence).where(OpportunityEvidence.opportunity_id == o.id)).all()
        d["evidence"] = [{"id": e.id, "type": e.evidence_type, "description": e.description,
                          "source_url": e.source_url, "created_at": iso(e.created_at)} for e in ev]
    return d


# ---------------- 系统 ----------------
@app.get("/api/health")
def health(db: Session = Depends(get_db)):
    total = db.scalar(select(func.count(Article.id)))
    last_job = db.scalar(select(CollectionJob).order_by(CollectionJob.started_at.desc()).limit(1))
    return {
        "status": "ok", "server_time_utc": iso(utcnow()), "server_time_shanghai": datetime.now(SH).isoformat(),
        "article_count": total, "llm_configured": llm_configured(), "search_configured": search_configured(),
        "intelligence_provider": "LLM" if llm_configured() else "RULE",
        "scheduler_enabled": settings.scheduler_enabled,
        "last_collection": job_dict(last_job) if last_job else None,
    }


@app.get("/api/categories")
def categories():
    return [{"code": c, "name": CATEGORY_NAMES[c], "short": CATEGORY_SHORT[c]} for c in CATEGORY_NAMES]


@app.get("/api/stats")
def stats(db: Session = Depends(get_db)):
    today = sh_date_str()
    day_start = datetime.strptime(today, "%Y-%m-%d").replace(tzinfo=SH).astimezone(timezone.utc)
    today_new = db.scalar(select(func.count(Article.id)).where(Article.collected_at >= day_start))
    high = db.scalar(select(func.count(Article.id)).where(Article.score >= 75, Article.collected_at >= day_start))
    opps = db.scalar(select(func.count(Opportunity.id)).where(Opportunity.stage != "CLOSED"))
    bookmarks = db.scalar(select(func.count(Article.id)).where(Article.bookmarked == True))  # noqa: E712
    # 关注客户动态（近7天）
    since = utcnow() - timedelta(days=7)
    recent = db.scalars(select(Article).where(Article.collected_at >= since)).all()
    cust_dynamic = sum(1 for a in recent if a.customers)
    return {"today_new": today_new, "today_high": high, "open_opportunities": opps,
            "bookmarks": bookmarks, "customer_dynamic_7d": cust_dynamic,
            "total_articles": db.scalar(select(func.count(Article.id)))}


# ---------------- 文章 ----------------
@app.get("/api/articles")
def list_articles(db: Session = Depends(get_db), category: str = "", customer: str = "",
                  q: str = "", bookmarked: bool = False, min_score: int = 0,
                  days: int = 0, sort: str = "time", page: int = 1, page_size: int = 20,
                  group_events: bool = True):
    stmt = select(Article)
    if bookmarked:
        stmt = stmt.where(Article.bookmarked == True)  # noqa: E712
    if min_score:
        stmt = stmt.where(Article.score >= min_score)
    if days:
        stmt = stmt.where(Article.collected_at >= utcnow() - timedelta(days=days))
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Article.title.ilike(like), Article.summary.ilike(like),
                              Article.content_text.ilike(like), Article.source_name.ilike(like)))
    # 客户名/别名打通：搜“比亚迪”也能命中仅含BYD的英文报道
    alias_names: set[str] = set()
    if q:
        custs = db.scalars(select(Customer)).all()
        aliases = db.scalars(select(CustomerAlias)).all()
        amap: dict[int, list[str]] = {}
        for al in aliases:
            amap.setdefault(al.customer_id, []).append(al.alias)
        for cu in custs:
            names = [cu.name] + amap.get(cu.id, [])
            if any(q.lower() in n.lower() or n.lower() in q.lower() for n in names if len(n) >= 2):
                alias_names.update(names)
    if sort == "score":
        stmt = stmt.order_by(Article.score.desc(), Article.collected_at.desc())
    else:
        stmt = stmt.order_by(func.coalesce(Article.published_at, Article.collected_at).desc())
    rows = db.scalars(stmt).all()
    if q and alias_names:
        extra = db.scalars(select(Article).order_by(Article.collected_at.desc()).limit(1000)).all()
        seen_ids = {a.id for a in rows}
        for a in extra:
            if a.id not in seen_ids and (set(a.customers or []) | set(a.companies or [])) & alias_names:
                rows.append(a)
                seen_ids.add(a.id)
    # JSON字段过滤（SQLite无JSON索引，量级可控）
    if category:
        rows = [a for a in rows if category in (a.categories or [])]
    if customer:
        rows = [a for a in rows if customer in (a.customers or []) or customer in (a.companies or [])]
    if group_events:
        seen, grouped = {}, []
        for a in rows:
            key = a.event_id or a.id
            if key in seen:
                seen[key]["event_count"] += 1
                continue
            d = article_dict(a)
            d["event_count"] = 1
            seen[key] = d
            grouped.append(d)
        # sort=score时事件组按组内最高分排序（避免低分首发掩盖高分后续报道）
        if sort == "score":
            grouped.sort(key=lambda d: -d["score"])
        rows_d = grouped
    else:
        rows_d = [article_dict(a) for a in rows]
    total = len(rows_d)
    start = (page - 1) * page_size
    return {"total": total, "page": page, "items": rows_d[start:start + page_size]}


@app.get("/api/articles/{article_id}")
def get_article(article_id: str, db: Session = Depends(get_db)):
    a = db.get(Article, article_id)
    if not a:
        raise HTTPException(404, "文章不存在")
    return article_dict(a, full=True, db=db)


@app.post("/api/articles/{article_id}/bookmark")
def toggle_bookmark(article_id: str, db: Session = Depends(get_db)):
    a = db.get(Article, article_id)
    if not a:
        raise HTTPException(404, "文章不存在")
    a.bookmarked = not a.bookmarked
    if a.bookmarked:
        if not db.scalar(select(Bookmark).where(Bookmark.article_id == a.id)):
            db.add(Bookmark(article_id=a.id))
    else:
        db.execute(delete(Bookmark).where(Bookmark.article_id == a.id))
    db.commit()
    return {"bookmarked": a.bookmarked}


@app.delete("/api/articles/{article_id}")
def delete_article(article_id: str, db: Session = Depends(get_db)):
    """删除文章（用于清理误导入/测试数据），同步清理全部关联记录。"""
    from .collectors.article_service import delete_article_cascade
    a = db.get(Article, article_id)
    if not a:
        raise HTTPException(404, "文章不存在")
    delete_article_cascade(db, a)
    return {"ok": True}


@app.post("/api/articles/{article_id}/reanalyze")
def reanalyze(article_id: str, db: Session = Depends(get_db)):
    a = db.get(Article, article_id)
    if not a:
        raise HTTPException(404, "文章不存在")
    a = reanalyze_article(db, a)
    return article_dict(a, full=True, db=db)


@app.post("/api/articles/{article_id}/fetch-content")
def fetch_content(article_id: str, db: Session = Depends(get_db)):
    """尝试抓取原文正文（公开可访问页面）。失败明确报告，不编造。"""
    a = db.get(Article, article_id)
    if not a:
        raise HTTPException(404, "文章不存在")
    if not a.original_url:
        raise HTTPException(400, "该文章无原文链接")
    try:
        page = fetch_and_extract(a.original_url)
    except Exception as e:
        raise HTTPException(502, f"原文抓取失败: {type(e).__name__}: {str(e)[:200]}")
    if not page.get("text"):
        a.content_status = "CONTENT_UNAVAILABLE"
        db.commit()
        return {"ok": False, "message": "页面可访问但正文不可提取（可能需要登录/动态渲染），已标记CONTENT_UNAVAILABLE"}
    a.content_text = page["text"]
    a.content_status = "FULL"
    if not a.published_at and page.get("published_at"):
        a.published_at = page["published_at"]
        a.date_status = "CONFIRMED"
    reanalyze_article(db, a)
    return {"ok": True, "article": article_dict(a, full=True, db=db)}


@app.post("/api/import/url")
def import_url(req: ImportUrlReq, db: Session = Depends(get_db)):
    """粘贴URL导入（含微信公众号公开文章链接）。"""
    url = req.url.strip()
    if not url.startswith(("http://", "https://")):
        raise HTTPException(400, "请提供以http(s)://开头的文章链接")
    title, author, published, text, site = "", "", None, "", ""
    fetch_error = ""
    try:
        page = fetch_and_extract(url)
        title = page.get("title", "")
        author = page.get("author", "")
        published = page.get("published_at")
        text = page.get("text", "")
        site = page.get("site_name", "")
    except Exception as e:
        fetch_error = f"{type(e).__name__}: {str(e)[:150]}"
    if not title:
        raise HTTPException(422, f"无法获取页面标题（{fetch_error or '页面无标题'}）。请改用手动输入标题+正文方式导入。")
    if not published:
        published = date_from_url(url)
    source_name = req.source_name or site or ("微信公众号" if "mp.weixin.qq.com" in url else "手动导入")
    method = "MANUAL_URL" if "mp.weixin.qq.com" not in url else "MANUAL_URL"
    a, status = save_article(db, title=title, url=url, source_name=source_name, author=author,
                             published_at=published, content_text=text, language="zh",
                             import_method=method, tags=req.tags, user_note=req.note,
                             skip_relevance_filter=True)
    if status == "DUPLICATE":
        return {"status": "DUPLICATE", "message": "该文章已存在", "article": article_dict(a)}
    result = {"status": "NEW", "article": article_dict(a, full=True, db=db)}
    if not text:
        result["warning"] = "正文无法获取，已保留标题/来源/链接并标记CONTENT_UNAVAILABLE，不会根据标题编造正文。"
    return result


@app.post("/api/import/text")
def import_text(req: ImportTextReq, db: Session = Depends(get_db)):
    if not req.title.strip():
        raise HTTPException(400, "标题不能为空")
    published = None
    if req.published_at:
        try:
            published = datetime.fromisoformat(req.published_at)
            if not published.tzinfo:
                published = published.replace(tzinfo=SH).astimezone(timezone.utc)
        except ValueError:
            raise HTTPException(400, "发布时间格式无效，请使用ISO格式如2026-12-21T08:00")
    a, status = save_article(db, title=req.title, url=req.url, source_name=req.source_name or "手动导入",
                             author=req.author, published_at=published, content_text=req.content,
                             language="zh", import_method="MANUAL_TEXT", tags=req.tags,
                             user_note=req.note, skip_relevance_filter=True)
    if status == "DUPLICATE":
        return {"status": "DUPLICATE", "message": "该文章已存在", "article": article_dict(a)}
    return {"status": "NEW", "article": article_dict(a, full=True, db=db)}


# ---------------- 来源管理 ----------------
@app.get("/api/sources")
def list_sources(db: Session = Depends(get_db)):
    return [source_dict(s) for s in db.scalars(select(Source).order_by(Source.priority, Source.id)).all()]


@app.post("/api/sources")
def create_source(req: SourceReq, db: Session = Depends(get_db)):
    if db.scalar(select(Source).where(Source.source_name == req.source_name)):
        raise HTTPException(409, "同名来源已存在")
    s = Source(**req.model_dump(), access_status="UNVERIFIED")
    db.add(s)
    db.commit()
    return source_dict(s)


@app.put("/api/sources/{source_id}")
def update_source(source_id: int, req: SourceReq, db: Session = Depends(get_db)):
    s = db.get(Source, source_id)
    if not s:
        raise HTTPException(404, "来源不存在")
    for k, v in req.model_dump().items():
        setattr(s, k, v)
    db.commit()
    return source_dict(s)


@app.delete("/api/sources/{source_id}")
def delete_source(source_id: int, db: Session = Depends(get_db)):
    s = db.get(Source, source_id)
    if not s:
        raise HTTPException(404, "来源不存在")
    db.delete(s)
    db.commit()
    return {"ok": True}


@app.post("/api/sources/{source_id}/collect")
def collect_one(source_id: int, window_hours: int = 24, db: Session = Depends(get_db)):
    s = db.get(Source, source_id)
    if not s:
        raise HTTPException(404, "来源不存在")
    job = collect_source(db, s, window_hours=window_hours)
    return job_dict(job)


@app.post("/api/collect")
def collect_now(background: BackgroundTasks, window_hours: int = 24, category: str = ""):
    """手动立即更新（后台执行，采集日志可查）。"""
    def _run():
        if not _collect_lock.acquire(blocking=False):
            return
        try:
            with SessionLocal() as db:
                collect_all(db, window_hours=window_hours, trigger="MANUAL", category=category or None)
        finally:
            _collect_lock.release()
    background.add_task(_run)
    return {"started": True, "window_hours": window_hours, "message": "采集已在后台启动，可在采集日志查看进度"}


@app.get("/api/jobs")
def list_jobs(limit: int = 50, db: Session = Depends(get_db)):
    jobs = db.scalars(select(CollectionJob).order_by(CollectionJob.started_at.desc()).limit(limit)).all()
    return [job_dict(j) for j in jobs]


# ---------------- 客户 ----------------
@app.get("/api/customers")
def list_customers(db: Session = Depends(get_db), sector: str = ""):
    stmt = select(Customer).order_by(Customer.priority, Customer.id)
    if sector:
        stmt = stmt.where(Customer.sector == sector)
    return [customer_dict(c, db) for c in db.scalars(stmt).all()]


@app.post("/api/customers")
def create_customer(req: CustomerReq, db: Session = Depends(get_db)):
    if db.scalar(select(Customer).where(Customer.name == req.name)):
        raise HTTPException(409, "客户已存在")
    data = req.model_dump(exclude={"aliases"})
    c = Customer(**data)
    db.add(c)
    db.flush()
    for al in req.aliases:
        db.add(CustomerAlias(customer_id=c.id, alias=al))
    db.commit()
    return customer_dict(c, db)


@app.put("/api/customers/{customer_id}")
def update_customer(customer_id: int, req: CustomerReq, db: Session = Depends(get_db)):
    c = db.get(Customer, customer_id)
    if not c:
        raise HTTPException(404, "客户不存在")
    for k, v in req.model_dump(exclude={"aliases"}).items():
        setattr(c, k, v)
    db.execute(delete(CustomerAlias).where(CustomerAlias.customer_id == c.id))
    for al in req.aliases:
        db.add(CustomerAlias(customer_id=c.id, alias=al))
    db.commit()
    return customer_dict(c, db)


@app.delete("/api/customers/{customer_id}")
def delete_customer(customer_id: int, db: Session = Depends(get_db)):
    c = db.get(Customer, customer_id)
    if not c:
        raise HTTPException(404, "客户不存在")
    db.execute(delete(CustomerAlias).where(CustomerAlias.customer_id == c.id))
    db.delete(c)
    db.commit()
    return {"ok": True}


@app.get("/api/customers/{customer_id}/articles")
def customer_articles(customer_id: int, db: Session = Depends(get_db), limit: int = 50):
    c = db.get(Customer, customer_id)
    if not c:
        raise HTTPException(404, "客户不存在")
    rows = db.scalars(select(Article).order_by(Article.collected_at.desc()).limit(500)).all()
    aliases = db.scalars(select(CustomerAlias).where(CustomerAlias.customer_id == c.id)).all()
    names = {c.name} | {a.alias for a in aliases}
    hits = [a for a in rows if names & (set(a.customers or []) | set(a.companies or []))][:limit]
    return [article_dict(a) for a in hits]


# ---------------- 机会 ----------------
@app.get("/api/opportunities")
def list_opportunities(db: Session = Depends(get_db), stage: str = "", customer: str = "",
                       q: str = "", bookmarked: bool = False):
    stmt = select(Opportunity).order_by(Opportunity.updated_at.desc())
    if stage:
        stmt = stmt.where(Opportunity.stage == stage)
    if customer:
        stmt = stmt.where(Opportunity.customer == customer)
    if bookmarked:
        stmt = stmt.where(Opportunity.bookmarked == True)  # noqa: E712
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(Opportunity.name.ilike(like), Opportunity.notes.ilike(like),
                              Opportunity.factory.ilike(like)))
    return [opp_dict(o, db) for o in db.scalars(stmt).all()]


@app.post("/api/opportunities")
def create_opportunity(req: OpportunityReq, db: Session = Depends(get_db)):
    news_source = ""
    if req.article_id:
        a = db.get(Article, req.article_id)
        if a:
            news_source = f"{a.source_name}: {a.title[:80]}"
    o = Opportunity(**req.model_dump(), news_source=news_source)
    db.add(o)
    db.flush()
    if req.article_id and a:
        db.add(OpportunityEvidence(opportunity_id=o.id, evidence_type="MEDIA_NEWS",
                                   description=a.title, source_url=a.original_url))
    db.commit()
    return opp_dict(o, db)


@app.put("/api/opportunities/{opp_id}")
def update_opportunity(opp_id: int, req: OpportunityReq, db: Session = Depends(get_db)):
    o = db.get(Opportunity, opp_id)
    if not o:
        raise HTTPException(404, "机会不存在")
    old_stage = o.stage
    for k, v in req.model_dump().items():
        setattr(o, k, v)
    # AI推断不得自动升级为确认项目：只有显式USER_CONFIRMED来源允许CONFIRMED_PROJECT
    if req.stage == "CONFIRMED_PROJECT" and old_stage != "CONFIRMED_PROJECT":
        o.origin = "USER_CONFIRMED"
        db.add(OpportunityEvidence(opportunity_id=o.id, evidence_type="USER_CONFIRMED",
                                   description=f"用户手动将状态升级为CONFIRMED_PROJECT（{utcnow().isoformat()}）"))
    db.commit()
    return opp_dict(o, db)


@app.delete("/api/opportunities/{opp_id}")
def delete_opportunity(opp_id: int, db: Session = Depends(get_db)):
    o = db.get(Opportunity, opp_id)
    if not o:
        raise HTTPException(404, "机会不存在")
    db.execute(delete(OpportunityEvidence).where(OpportunityEvidence.opportunity_id == o.id))
    db.delete(o)
    db.commit()
    return {"ok": True}


@app.post("/api/opportunities/{opp_id}/bookmark")
def bookmark_opportunity(opp_id: int, db: Session = Depends(get_db)):
    o = db.get(Opportunity, opp_id)
    if not o:
        raise HTTPException(404, "机会不存在")
    o.bookmarked = not o.bookmarked
    db.commit()
    return {"bookmarked": o.bookmarked}


@app.post("/api/opportunities/{opp_id}/evidence")
def add_evidence(opp_id: int, req: EvidenceReq, db: Session = Depends(get_db)):
    o = db.get(Opportunity, opp_id)
    if not o:
        raise HTTPException(404, "机会不存在")
    db.add(OpportunityEvidence(opportunity_id=o.id, evidence_type=req.evidence_type,
                               description=req.description, source_url=req.source_url))
    db.commit()
    return opp_dict(o, db)


@app.get("/api/opportunities/export")
def export_opportunities(format: str = "csv", db: Session = Depends(get_db)):
    opps = db.scalars(select(Opportunity).order_by(Opportunity.updated_at.desc())).all()
    if format == "md":
        lines = ["# AutoInsight AI 机会导出", "", f"导出时间：{datetime.now(SH).strftime('%Y-%m-%d %H:%M')}", ""]
        for o in opps:
            lines += [f"## {o.name}", f"- 客户：{o.customer} | 工厂：{o.factory} | 工艺：{o.process}",
                      f"- 状态：{o.stage} | 信息来源：{o.origin}",
                      f"- 自动化需求：{'、'.join(o.automation_needs)}",
                      f"- 候选方案：{'、'.join(o.candidate_solutions)}",
                      f"- 建议行动：{o.suggested_action}", f"- 新闻来源：{o.news_source}",
                      f"- 备注：{o.notes}", ""]
        return PlainTextResponse("\n".join(lines), media_type="text/markdown; charset=utf-8")
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["机会名称", "客户", "工厂", "制造工艺", "状态", "信息来源", "自动化需求", "候选方案", "建议行动", "下次跟进", "新闻来源", "备注"])
    for o in opps:
        w.writerow([o.name, o.customer, o.factory, o.process, o.stage, o.origin,
                    "、".join(o.automation_needs), "、".join(o.candidate_solutions),
                    o.suggested_action, o.next_followup_date, o.news_source, o.notes])
    return PlainTextResponse("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8")


# ---------------- 深度研究 ----------------
@app.post("/api/research")
def start_research(article_id: str, background: BackgroundTasks, db: Session = Depends(get_db)):
    a = db.get(Article, article_id)
    if not a:
        raise HTTPException(404, "文章不存在")
    running = db.scalar(select(ResearchTask).where(ResearchTask.article_id == article_id,
                                                  ResearchTask.status.in_(["PENDING", "RUNNING"])))
    if running:
        return {"task_id": running.id, "status": running.status, "message": "该文章已有进行中的研究任务"}
    task = ResearchTask(article_id=article_id, provider="LLM" if llm_configured() else "RULE")
    db.add(task)
    db.commit()

    def _run(task_id):
        with SessionLocal() as s2:
            t = s2.get(ResearchTask, task_id)
            run_research(s2, t)
    background.add_task(_run, task.id)
    return {"task_id": task.id, "status": "PENDING"}


@app.get("/api/research/tasks")
def research_tasks(db: Session = Depends(get_db), limit: int = 30):
    tasks = db.scalars(select(ResearchTask).order_by(ResearchTask.created_at.desc()).limit(limit)).all()
    out = []
    for t in tasks:
        a = db.get(Article, t.article_id)
        report = db.scalar(select(ResearchReport).where(ResearchReport.task_id == t.id))
        out.append({"id": t.id, "article_id": t.article_id, "article_title": a.title if a else "",
                    "status": t.status, "progress": t.progress, "provider": t.provider,
                    "error": t.error, "created_at": iso(t.created_at),
                    "report_id": report.id if report else None})
    return out


@app.get("/api/research/tasks/{task_id}")
def research_task_detail(task_id: int, db: Session = Depends(get_db)):
    t = db.get(ResearchTask, task_id)
    if not t:
        raise HTTPException(404, "任务不存在")
    return {"id": t.id, "article_id": t.article_id, "status": t.status, "progress": t.progress,
            "steps_log": t.steps_log, "provider": t.provider, "error": t.error}


@app.get("/api/research/reports/{report_id}")
def research_report(report_id: int, db: Session = Depends(get_db)):
    r = db.get(ResearchReport, report_id)
    if not r:
        raise HTTPException(404, "报告不存在")
    return {"id": r.id, "article_id": r.article_id, "title": r.title, "markdown": r.markdown,
            "sections": r.sections, "references": r.references,
            "search_available": r.search_available, "provider": r.provider, "created_at": iso(r.created_at)}


@app.get("/api/research/reports")
def research_reports(db: Session = Depends(get_db), limit: int = 30):
    reports = db.scalars(select(ResearchReport).order_by(ResearchReport.created_at.desc()).limit(limit)).all()
    return [{"id": r.id, "article_id": r.article_id, "title": r.title, "provider": r.provider,
             "search_available": r.search_available, "created_at": iso(r.created_at)} for r in reports]


# ---------------- 简报 ----------------
@app.get("/api/briefings")
def list_briefings(db: Session = Depends(get_db), limit: int = 30):
    bs = db.scalars(select(DailyBriefing).order_by(DailyBriefing.briefing_date.desc()).limit(limit)).all()
    return [{"date": b.briefing_date, "stats": b.stats, "provider": b.provider, "created_at": iso(b.created_at)} for b in bs]


@app.get("/api/briefings/{date_str}")
def get_briefing(date_str: str, db: Session = Depends(get_db)):
    b = db.scalar(select(DailyBriefing).where(DailyBriefing.briefing_date == date_str))
    if not b:
        raise HTTPException(404, "该日期简报不存在，可先生成")
    return {"date": b.briefing_date, "markdown": b.markdown, "stats": b.stats,
            "top_article_ids": b.top_article_ids, "provider": b.provider}


@app.post("/api/briefings/generate")
def gen_briefing(date_str: str = "", force: bool = True, db: Session = Depends(get_db)):
    b = generate_briefing(db, date_str or None, force=force)
    return {"date": b.briefing_date, "markdown": b.markdown, "stats": b.stats}


@app.get("/api/briefings/{date_str}/markdown")
def briefing_md(date_str: str, db: Session = Depends(get_db)):
    b = db.scalar(select(DailyBriefing).where(DailyBriefing.briefing_date == date_str))
    if not b:
        raise HTTPException(404, "简报不存在")
    return PlainTextResponse(b.markdown, media_type="text/markdown; charset=utf-8")


# ---------------- 设置 / AI状态 ----------------
@app.get("/api/settings")
def get_settings(db: Session = Depends(get_db)):
    rows = db.scalars(select(UserSetting)).all()
    return {r.key: r.value for r in rows}


@app.put("/api/settings")
def put_settings(data: dict, db: Session = Depends(get_db)):
    for k, v in data.items():
        row = db.get(UserSetting, str(k))
        if row:
            row.value = str(v)
        else:
            db.add(UserSetting(key=str(k), value=str(v)))
    db.commit()
    return {"ok": True}


@app.get("/api/ai/status")
def ai_status():
    return {
        "llm_configured": llm_configured(),
        "provider": "LLM" if llm_configured() else "RULE",
        "model": settings.llm_model if llm_configured() else "",
        "api_base": settings.llm_api_base if llm_configured() else "",
        "api_key_masked": (settings.llm_api_key[:4] + "****" + settings.llm_api_key[-4:]) if llm_configured() and len(settings.llm_api_key) > 8 else "",
        "search_configured": search_configured(),
        "message": "AI增强已启用（失败自动回退规则引擎）" if llm_configured() else "未配置AI服务——规则引擎运行中，全部核心功能可用。如需AI增强请在后端.env配置LLM_API_BASE/LLM_API_KEY/LLM_MODEL。",
    }


@app.get("/api/ai/logs")
def ai_logs(limit: int = 50, db: Session = Depends(get_db)):
    logs = db.scalars(select(AIAnalysisLog).order_by(AIAnalysisLog.created_at.desc()).limit(limit)).all()
    return [{"id": l.id, "article_id": l.article_id, "task_type": l.task_type, "provider": l.provider,
             "status": l.status, "detail": l.detail[:200], "created_at": iso(l.created_at)} for l in logs]


# ---------------- PWA Share Target（真实路径重定向到Hash路由） ----------------
from fastapi.responses import RedirectResponse
from urllib.parse import quote


@app.get("/share-target")
def share_target(title: str = "", text: str = "", url: str = ""):
    qs = "&".join(f"{k}={quote(v)}" for k, v in [("title", title), ("text", text), ("url", url)] if v)
    return RedirectResponse(f"/#/import{'?' + qs if qs else ''}")


# ---------------- 前端静态托管（生产模式） ----------------
if settings.frontend_dist.exists():
    app.mount("/assets", StaticFiles(directory=settings.frontend_dist / "assets"), name="assets")

    @app.get("/{full_path:path}")
    def spa(full_path: str):
        candidate = settings.frontend_dist / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(settings.frontend_dist / "index.html")