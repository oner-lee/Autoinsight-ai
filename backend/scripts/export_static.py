"""静态导出：真实采集→规则分析→简报→把所有只读API响应导出为JSON文件。

用于 Netlify 等纯静态托管（配合 GitHub Actions 每日定时运行）：
  python scripts/export_static.py            # 采集(24h窗口)+分析+简报+导出
  python scripts/export_static.py --no-collect  # 仅导出当前库数据

输出到 frontend/dist/data/*.json，前端静态模式（window.AUTOINSIGHT_STATIC=true）
按相同查询参数读取对应文件。所有数据均来自真实采集与规则引擎，绝不伪造。
"""
import json
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))
os.environ.setdefault("SCHEDULER_ENABLED", "0")  # 导出进程不启动定时器

from app.database import Base, engine, SessionLocal, ensure_new_columns  # noqa: E402
from app.seed import seed_sources, seed_customers  # noqa: E402
from app import main as m  # noqa: E402  复用真实API处理函数，保证响应结构一致
from app.collectors.rss_collector import collect_all  # noqa: E402
from app.services.briefing_research import generate_briefing, sh_date_str  # noqa: E402

OUT = BACKEND.parent / "frontend" / "dist" / "data"


def dump(name: str, obj) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    p = OUT / f"{name}.json"
    p.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"  {p.name}: {p.stat().st_size} bytes")


def export_all(db) -> int:
    count = 0

    def emit(name, obj):
        nonlocal count
        dump(name, obj)
        count += 1

    def article_snap(params: dict, page_size: int = 15):
        """与前端 snapFile 完全一致的命名：剔除空/0值，category→cat、min_score→ms、
        page_size→size，按参数名字母序拼 key-value。"""
        keymap = {"page_size": "size", "category": "cat", "min_score": "ms"}
        norm = sorted((keymap.get(k, k), str(v)) for k, v in params.items()
                      if v not in ("", 0, False, None))
        suffix = "_".join(f"{k}-{v}" for k, v in norm)
        name = "articles" + ("_" + suffix if suffix else "")
        emit(name, m.list_articles(db, **params))

    # ---- 固定端点 ----
    emit("health", m.health(db))
    emit("stats", m.stats(db))
    emit("categories", m.categories())
    emit("sources", m.list_sources(db))
    emit("jobs", m.list_jobs(50, db))
    emit("customers", m.list_customers(db))
    emit("opportunities", m.list_opportunities(db))
    emit("briefings", m.list_briefings(db, 30))
    emit("research_tasks", m.research_tasks(db, 30))
    emit("research_reports", m.research_reports(db, 30))
    emit("settings", m.get_settings(db))
    emit("ai_status", m.ai_status())

    # ---- 文章列表：覆盖前端全部筛选组合（Home/Discover/Bookmarks） ----
    from app.intelligence.rule_engine import CATEGORY_NAMES
    from sqlalchemy import select
    from app.models import Article, Customer, ResearchReport
    cats = [""] + list(CATEGORY_NAMES.keys())
    # Home：分类×排序×前3页
    for cat in cats:
        for sort in ["time", "score"]:
            for page in [1, 2, 3]:
                article_snap({"category": cat, "sort": sort, "page": page, "page_size": 15})
    # Discover 默认视图
    article_snap({"page": 1, "page_size": 15, "sort": "time"})
    # Discover：分类×时间×评分×客户 全组合（前端任意叠加筛选都有快照）
    for cat in cats:
        for days in [0, 1, 3, 7, 30]:
            for ms in [0, 60, 75, 90]:
                article_snap({"category": cat, "days": days, "min_score": ms,
                              "page": 1, "page_size": 15, "sort": "time"})
    emit("articles_bookmarked_page-1_size-100", m.list_articles(db, bookmarked=True, page_size=100))
    # 按客户筛选（全部观察客户，含时间/评分交叉）
    for c in db.scalars(select(Customer)).all():
        for days in [0, 1, 3, 7, 30]:
            for ms in [0, 60, 75, 90]:
                article_snap({"customer": c.name, "days": days, "min_score": ms,
                              "page": 1, "page_size": 15, "sort": "time"})
    # 全量分组列表（静态模式关键词搜索在前端过滤用）
    emit("articles_all", m.list_articles(db, page=1, page_size=10000, sort="time"))

    # ---- 文章详情（全量，含正文/证据/同事件报道） ----
    articles = db.scalars(select(Article)).all()
    for a in articles:
        emit(f"article_{a.id}", m.get_article(a.id, db))

    # ---- 客户历史新闻 ----
    for c in db.scalars(select(Customer)).all():
        emit(f"customer_{c.id}_articles", m.customer_articles(c.id, db, 50))

    # ---- 简报详情 ----
    for b in m.list_briefings(db, 30):
        emit(f"briefing_{b['date']}", m.get_briefing(b["date"], db))

    # ---- 研究报告详情 ----
    for r in db.scalars(select(ResearchReport)).all():
        emit(f"research_report_{r.id}", m.research_report(r.id, db))

    return count


def main():
    no_collect = "--no-collect" in sys.argv
    Base.metadata.create_all(engine)
    ensure_new_columns()
    with SessionLocal() as db:
        seed_sources(db)
        seed_customers(db)
        if not no_collect:
            print("[1/3] 真实采集（24h窗口，全部启用源）...")
            jobs = collect_all(db, window_hours=24, trigger="SCHEDULED")
            ok = sum(1 for j in jobs if j.status == "SUCCESS")
            new = sum(j.new_articles for j in jobs)
            print(f"  完成：{ok}/{len(jobs)}源成功，新增{new}条")
        print("[2/3] 生成今日简报...")
        b = generate_briefing(db, sh_date_str(), force=True)
        print(f"  {b.briefing_date}: {b.stats}")
        print("[3/3] 导出静态JSON...")
        n = export_all(db)
        print(f"完成：共导出 {n} 个文件 → {OUT}")


if __name__ == "__main__":
    main()