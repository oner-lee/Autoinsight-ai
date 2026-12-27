"""数据模型：覆盖需求十七的全部数据表。时间统一存UTC，界面显示上海时间。"""
from datetime import datetime, timezone
from sqlalchemy import (
    String, Text, Integer, Float, Boolean, DateTime, ForeignKey, UniqueConstraint, Index, JSON
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .database import Base


def utcnow():
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class Source(Base, TimestampMixin):
    __tablename__ = "sources"
    id: Mapped[int] = mapped_column(primary_key=True)
    source_name: Mapped[str] = mapped_column(String(200), index=True)
    source_type: Mapped[str] = mapped_column(String(40))  # NEWS_SITE/RSS/WECHAT_MP/WECHAT_VIDEO/COMPANY_SITE/ASSOCIATION/TENDER/MANUAL_URL
    account_id: Mapped[str] = mapped_column(String(200), default="")
    homepage_url: Mapped[str] = mapped_column(String(1000), default="")
    feed_url: Mapped[str] = mapped_column(String(1000), default="")
    category: Mapped[str] = mapped_column(String(40), default="")
    priority: Mapped[int] = mapped_column(Integer, default=3)  # 1最高 5最低
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    collection_method: Mapped[str] = mapped_column(String(40), default="MANUAL_URL")
    # RSS/PUBLIC_WEB/SEARCH_API/OFFICIAL_API/MANUAL_URL/MANUAL_TEXT/MANUAL_TRANSCRIPT
    access_status: Mapped[str] = mapped_column(String(40), default="UNVERIFIED")
    # OK/FAILED/UNVERIFIED/NEEDS_USER_LINK/UNSUPPORTED
    language: Mapped[str] = mapped_column(String(10), default="zh")
    notes: Mapped[str] = mapped_column(Text, default="")


class Article(Base, TimestampMixin):
    __tablename__ = "articles"
    id: Mapped[str] = mapped_column(String(40), primary_key=True)  # uuid hex，稳定唯一ID
    title: Mapped[str] = mapped_column(String(1000), index=True)
    canonical_url: Mapped[str] = mapped_column(String(2000), unique=True)
    original_url: Mapped[str] = mapped_column(String(2000), default="")
    author: Mapped[str] = mapped_column(String(200), default="")
    source_name: Mapped[str] = mapped_column(String(200), default="")
    source_id: Mapped[int | None] = mapped_column(ForeignKey("sources.id"), nullable=True)
    language: Mapped[str] = mapped_column(String(10), default="zh")
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)
    date_status: Mapped[str] = mapped_column(String(20), default="UNKNOWN_DATE")  # CONFIRMED/UNKNOWN_DATE
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    content_status: Mapped[str] = mapped_column(String(30), default="FULL")  # FULL/SUMMARY_ONLY/CONTENT_UNAVAILABLE
    raw_summary: Mapped[str] = mapped_column(Text, default="")  # RSS自带描述（真实获取）
    content_text: Mapped[str] = mapped_column(Text, default="")  # 抓取/导入的正文
    summary: Mapped[str] = mapped_column(Text, default="")  # 抽取式/LLM摘要
    summary_method: Mapped[str] = mapped_column(String(20), default="")  # EXTRACTIVE/LLM/FEED_DESC/NONE
    categories: Mapped[list] = mapped_column(JSON, default=list)  # 分类code列表
    companies: Mapped[list] = mapped_column(JSON, default=list)
    customers: Mapped[list] = mapped_column(JSON, default=list)  # 命中的观察客户名
    products: Mapped[list] = mapped_column(JSON, default=list)
    technologies: Mapped[list] = mapped_column(JSON, default=list)
    processes: Mapped[list] = mapped_column(JSON, default=list)  # 制造工艺
    investment_signals: Mapped[list] = mapped_column(JSON, default=list)
    di_opportunities: Mapped[list] = mapped_column(JSON, default=list)  # [{need, solutions, note}]
    score: Mapped[int] = mapped_column(Integer, default=0, index=True)
    score_breakdown: Mapped[dict] = mapped_column(JSON, default=dict)
    credibility: Mapped[str] = mapped_column(String(20), default="MEDIUM")
    importance_label: Mapped[str] = mapped_column(String(20), default="一般资讯")
    analysis_status: Mapped[str] = mapped_column(String(20), default="RULE")  # RULE/LLM/PENDING
    event_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)  # 同事件聚合
    import_method: Mapped[str] = mapped_column(String(30), default="RSS")  # RSS/WEB/MANUAL_URL/MANUAL_TEXT/SHARE
    tags: Mapped[list] = mapped_column(JSON, default=list)  # 用户标签
    user_note: Mapped[str] = mapped_column(Text, default="")
    bookmarked: Mapped[bool] = mapped_column(Boolean, default=False, index=True)

    __table_args__ = (
        Index("ix_articles_title_search", "title"),
        Index("ix_articles_event", "event_id"),
    )


class ArticleSource(Base):
    """同一事件多个媒体报道"""
    __tablename__ = "article_sources"
    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[str] = mapped_column(String(40), index=True)
    article_id: Mapped[str] = mapped_column(ForeignKey("articles.id"))
    source_name: Mapped[str] = mapped_column(String(200))
    url: Mapped[str] = mapped_column(String(2000))
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    __table_args__ = (UniqueConstraint("event_id", "article_id"),)


class ArticleCategory(Base):
    __tablename__ = "article_categories"
    id: Mapped[int] = mapped_column(primary_key=True)
    article_id: Mapped[str] = mapped_column(ForeignKey("articles.id"), index=True)
    category: Mapped[str] = mapped_column(String(40))
    matched_keywords: Mapped[list] = mapped_column(JSON, default=list)
    __table_args__ = (UniqueConstraint("article_id", "category"),)


class Company(Base, TimestampMixin):
    __tablename__ = "companies"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    aliases: Mapped[list] = mapped_column(JSON, default=list)
    domain: Mapped[str] = mapped_column(String(200), default="")


class ArticleEntity(Base):
    __tablename__ = "article_entities"
    id: Mapped[int] = mapped_column(primary_key=True)
    article_id: Mapped[str] = mapped_column(ForeignKey("articles.id"), index=True)
    entity_type: Mapped[str] = mapped_column(String(30))  # COMPANY/PRODUCT/TECH/PROCESS/FACTORY
    entity_name: Mapped[str] = mapped_column(String(300))
    evidence: Mapped[str] = mapped_column(Text, default="")  # 命中原文片段
    claim_type: Mapped[str] = mapped_column(String(30), default="CONFIRMED_FACT")
    # CONFIRMED_FACT/REASONABLE_INFERENCE/UNVERIFIED_HYPOTHESIS/RECOMMENDATION


class Customer(Base, TimestampMixin):
    __tablename__ = "customers"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    priority: Mapped[int] = mapped_column(Integer, default=3)
    sector: Mapped[str] = mapped_column(String(20), default="", index=True)  # OEM/EDRIVE/ICE/CHASSIS/AXIAL/MFG/INDAI/LOGISTICS
    business_domain: Mapped[str] = mapped_column(Text, default="")
    products: Mapped[list] = mapped_column(JSON, default=list)  # 关注产品
    factories: Mapped[list] = mapped_column(JSON, default=list)  # [{name, source_url, confirmed}]
    technologies: Mapped[list] = mapped_column(JSON, default=list)  # 关注技术
    processes: Mapped[list] = mapped_column(JSON, default=list)
    existing_standards: Mapped[str] = mapped_column(Text, default="")  # 如"Transline机加工标准"
    open_questions: Mapped[list] = mapped_column(JSON, default=list)
    notes: Mapped[str] = mapped_column(Text, default="")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class CustomerAlias(Base):
    __tablename__ = "customer_aliases"
    id: Mapped[int] = mapped_column(primary_key=True)
    customer_id: Mapped[int] = mapped_column(ForeignKey("customers.id"), index=True)
    alias: Mapped[str] = mapped_column(String(200), index=True)
    __table_args__ = (UniqueConstraint("customer_id", "alias"),)


class Opportunity(Base, TimestampMixin):
    __tablename__ = "opportunities"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(500))
    customer: Mapped[str] = mapped_column(String(200), default="", index=True)
    factory: Mapped[str] = mapped_column(String(300), default="")
    process: Mapped[str] = mapped_column(String(300), default="")
    stage: Mapped[str] = mapped_column(String(30), default="INDUSTRY_SIGNAL", index=True)
    # INDUSTRY_SIGNAL/POTENTIAL_LEAD/NEEDS_VERIFICATION/CONFIRMED_PROJECT/FOLLOW_UP/CLOSED
    article_id: Mapped[str | None] = mapped_column(ForeignKey("articles.id"), nullable=True)
    news_source: Mapped[str] = mapped_column(String(500), default="")
    automation_needs: Mapped[list] = mapped_column(JSON, default=list)
    candidate_solutions: Mapped[list] = mapped_column(JSON, default=list)
    suggested_action: Mapped[str] = mapped_column(Text, default="")
    next_followup_date: Mapped[str] = mapped_column(String(20), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    origin: Mapped[str] = mapped_column(String(20), default="AI_INFERENCE")  # MEDIA_NEWS/AI_INFERENCE/USER_CONFIRMED
    bookmarked: Mapped[bool] = mapped_column(Boolean, default=False)


class OpportunityEvidence(Base):
    __tablename__ = "opportunity_evidence"
    id: Mapped[int] = mapped_column(primary_key=True)
    opportunity_id: Mapped[int] = mapped_column(ForeignKey("opportunities.id"), index=True)
    evidence_type: Mapped[str] = mapped_column(String(30), default="MEDIA_NEWS")  # MEDIA_NEWS/AI_INFERENCE/USER_CONFIRMED
    description: Mapped[str] = mapped_column(Text)
    source_url: Mapped[str] = mapped_column(String(2000), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ResearchTask(Base, TimestampMixin):
    __tablename__ = "research_tasks"
    id: Mapped[int] = mapped_column(primary_key=True)
    article_id: Mapped[str] = mapped_column(ForeignKey("articles.id"), index=True)
    status: Mapped[str] = mapped_column(String(20), default="PENDING")  # PENDING/RUNNING/DONE/FAILED/LIMITED
    progress: Mapped[str] = mapped_column(String(200), default="")
    steps_log: Mapped[list] = mapped_column(JSON, default=list)
    provider: Mapped[str] = mapped_column(String(20), default="RULE")
    error: Mapped[str] = mapped_column(Text, default="")


class ResearchReport(Base, TimestampMixin):
    __tablename__ = "research_reports"
    id: Mapped[int] = mapped_column(primary_key=True)
    task_id: Mapped[int] = mapped_column(ForeignKey("research_tasks.id"), index=True)
    article_id: Mapped[str] = mapped_column(ForeignKey("articles.id"), index=True)
    title: Mapped[str] = mapped_column(String(500))
    markdown: Mapped[str] = mapped_column(Text)
    sections: Mapped[dict] = mapped_column(JSON, default=dict)
    references: Mapped[list] = mapped_column(JSON, default=list)  # [{title,url}]
    search_available: Mapped[bool] = mapped_column(Boolean, default=False)
    provider: Mapped[str] = mapped_column(String(20), default="RULE")


class DailyBriefing(Base, TimestampMixin):
    __tablename__ = "daily_briefings"
    id: Mapped[int] = mapped_column(primary_key=True)
    briefing_date: Mapped[str] = mapped_column(String(10), unique=True)  # YYYY-MM-DD 上海日期
    markdown: Mapped[str] = mapped_column(Text)
    top_article_ids: Mapped[list] = mapped_column(JSON, default=list)
    stats: Mapped[dict] = mapped_column(JSON, default=dict)
    provider: Mapped[str] = mapped_column(String(20), default="RULE")


class Bookmark(Base):
    __tablename__ = "bookmarks"
    id: Mapped[int] = mapped_column(primary_key=True)
    article_id: Mapped[str] = mapped_column(ForeignKey("articles.id"), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    note: Mapped[str] = mapped_column(Text, default="")


class UserSetting(Base):
    __tablename__ = "user_settings"
    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text, default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class CollectionJob(Base):
    __tablename__ = "collection_jobs"
    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int | None] = mapped_column(ForeignKey("sources.id"), nullable=True)
    source_name: Mapped[str] = mapped_column(String(200), default="")
    trigger: Mapped[str] = mapped_column(String(20), default="MANUAL")  # MANUAL/SCHEDULED
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="RUNNING")  # RUNNING/SUCCESS/PARTIAL/FAILED/SKIPPED
    fetched_count: Mapped[int] = mapped_column(Integer, default=0)
    new_count: Mapped[int] = mapped_column(Integer, default=0)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0)
    failed_count: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str] = mapped_column(Text, default="")
    window_hours: Mapped[int] = mapped_column(Integer, default=24)


class AIAnalysisLog(Base):
    __tablename__ = "ai_analysis_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    article_id: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    task_type: Mapped[str] = mapped_column(String(30))  # SUMMARY/CLASSIFY/ENTITIES/OPPORTUNITY/RESEARCH/BRIEFING
    provider: Mapped[str] = mapped_column(String(20))  # RULE/LLM
    status: Mapped[str] = mapped_column(String(20), default="OK")  # OK/FAILED/FALLBACK
    detail: Mapped[str] = mapped_column(Text, default="")
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)