"""RSS采集器：真实公开Feed获取。失败有明确日志，绝不伪造文章。"""
import logging
from datetime import timedelta

import feedparser
import httpx
from bs4 import BeautifulSoup
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..models import Source, CollectionJob, utcnow
from .article_service import save_article
from .url_utils import parse_pub_date, date_from_url
from .web_extractor import fetch_and_extract, UA

log = logging.getLogger("autoinsight.collector")


def collect_source(db: Session, source: Source, window_hours: int = 24,
                   trigger: str = "MANUAL", fetch_fulltext: bool | None = None) -> CollectionJob:
    job = CollectionJob(source_id=source.id, source_name=source.source_name,
                        trigger=trigger, window_hours=window_hours)
    db.add(job)
    db.commit()

    if source.collection_method not in ("RSS", "PUBLIC_WEB") or not source.feed_url:
        job.status = "SKIPPED"
        job.error_message = f"采集方式 {source.collection_method} 不支持自动采集，需要用户提供文章链接"
        job.finished_at = utcnow()
        source.last_checked_at = utcnow()
        source.access_status = "NEEDS_USER_LINK" if source.collection_method.startswith("MANUAL") else "UNSUPPORTED"
        db.commit()
        return job

    window_start = utcnow() - timedelta(hours=window_hours)
    fulltext_budget = settings.fulltext_max_per_run if (fetch_fulltext if fetch_fulltext is not None else settings.fetch_fulltext) else 0
    errors = []
    try:
        resp = httpx.get(source.feed_url, timeout=settings.collect_timeout, follow_redirects=True,
                         headers={"User-Agent": UA})
        resp.raise_for_status()
        feed = feedparser.parse(resp.content)
        if not feed.entries and feed.bozo:
            raise ValueError(f"RSS格式错误: {str(feed.bozo_exception)[:150]}")

        for entry in feed.entries:
            job.fetched_count += 1
            try:
                title = (entry.get("title") or "").strip()
                # 部分Feed（如新华网）标题内嵌HTML链接，需去标签
                if "<" in title:
                    title = BeautifulSoup(title, "html.parser").get_text(" ", strip=True)
                link = (entry.get("link") or "").strip()
                if not title or not link:
                    job.failed_count += 1
                    continue
                published = parse_pub_date(entry.get("published_parsed") or entry.get("updated_parsed")
                                           or entry.get("published") or entry.get("updated"))
                if not published:
                    published = date_from_url(link)
                # 时间窗口过滤：无日期的条目保留并标记UNKNOWN_DATE（不误判为旧闻丢弃）
                if published and published < window_start:
                    job.duplicate_count += 0  # 超窗口不计失败
                    continue
                desc = entry.get("summary") or entry.get("description") or ""
                content_text = ""
                # 高分潜力条目抓正文（先用标题+描述预判）
                if fulltext_budget > 0:
                    from ..intelligence.rule_engine import rule_engine
                    pre = rule_engine.analyze(title, desc, source.source_name)
                    if pre["score"] >= 40 or pre["customers"]:
                        try:
                            page = fetch_and_extract(link)
                            content_text = page.get("text", "")
                            if not published and page.get("published_at"):
                                published = page["published_at"]
                            fulltext_budget -= 1
                        except Exception as fe:
                            errors.append(f"正文抓取失败 {link[:80]}: {type(fe).__name__}")
                _, status = save_article(
                    db, title=title, url=link, source_name=source.source_name, source_id=source.id,
                    author=entry.get("author", ""), published_at=published, feed_desc=desc,
                    content_text=content_text, language=source.language, import_method="RSS")
                if status == "NEW":
                    job.new_count += 1
                elif status == "DUPLICATE":
                    job.duplicate_count += 1
            except Exception as ee:
                job.failed_count += 1
                errors.append(f"条目处理失败: {type(ee).__name__}: {str(ee)[:100]}")
                log.exception("entry failed")
                db.rollback()

        job.status = "SUCCESS" if not errors else "PARTIAL"
        job.error_message = "; ".join(errors[:10])
        source.last_checked_at = utcnow()
        source.last_success_at = utcnow()
        source.access_status = "OK"
    except Exception as e:
        job.status = "FAILED"
        job.error_message = f"{type(e).__name__}: {str(e)[:300]}"
        source.last_checked_at = utcnow()
        source.access_status = "FAILED"
        source.notes = (source.notes or "")
        log.error("source %s failed: %s", source.source_name, e)
    job.finished_at = utcnow()
    db.commit()
    return job


def collect_all(db: Session, window_hours: int = 24, trigger: str = "MANUAL",
                category: str | None = None) -> list[CollectionJob]:
    q = select(Source).where(Source.enabled == True)  # noqa: E712
    if category:
        q = q.where(Source.category == category)
    sources = db.scalars(q).all()
    jobs = []
    for s in sources:
        jobs.append(collect_source(db, s, window_hours, trigger))
    return jobs