"""预置数据：真实可访问的新闻源 + 微信公众号观察清单（未验证，不伪造） + 观察客户。"""
from sqlalchemy import select
from sqlalchemy.orm import Session
from .models import Source, Customer, CustomerAlias
from .intelligence.rule_engine import CUST_KB

# 已在开发环境实测可访问的公开RSS（2026-12-21验证）
PRESET_SOURCES = [
    {"source_name": "CnEVPost", "source_type": "RSS", "feed_url": "https://cnevpost.com/feed/",
     "homepage_url": "https://cnevpost.com", "category": "EDRIVE", "priority": 1,
     "collection_method": "RSS", "language": "en", "access_status": "OK",
     "notes": "中国新能源汽车英文媒体，报道及时，含制造/产能动态"},
    {"source_name": "CarNewsChina", "source_type": "RSS", "feed_url": "https://carnewschina.com/feed/",
     "homepage_url": "https://carnewschina.com", "category": "INVEST", "priority": 2,
     "collection_method": "RSS", "language": "en", "access_status": "OK",
     "notes": "中国汽车行业英文媒体"},
    {"source_name": "Electrive", "source_type": "RSS", "feed_url": "https://www.electrive.com/feed/",
     "homepage_url": "https://www.electrive.com", "category": "EDRIVE", "priority": 2,
     "collection_method": "RSS", "language": "en", "access_status": "OK",
     "notes": "全球电驱/电动化专业媒体，含工厂投资报道"},
    {"source_name": "InsideEVs", "source_type": "RSS", "feed_url": "https://insideevs.com/rss/news/all/",
     "homepage_url": "https://insideevs.com", "category": "EDRIVE", "priority": 3,
     "collection_method": "RSS", "language": "en", "access_status": "OK",
     "notes": "电动车行业媒体"},
    {"source_name": "新华网汽车", "source_type": "RSS", "feed_url": "http://www.news.cn/auto/news_auto.xml",
     "homepage_url": "http://www.news.cn/auto/", "category": "INVEST", "priority": 2,
     "collection_method": "RSS", "language": "zh", "access_status": "OK",
     "notes": "官方媒体，可信度高。注意：该Feed无pubDate且含历史文章，发布时间从URL/正文识别，无法确认时标记UNKNOWN_DATE"},
    {"source_name": "IT之家", "source_type": "RSS", "feed_url": "https://www.ithome.com/rss/",
     "homepage_url": "https://www.ithome.com", "category": "DIGITAL", "priority": 3,
     "collection_method": "RSS", "language": "zh", "access_status": "OK",
     "notes": "中文科技媒体（全行业），仅汽车相关文章入库，其余自动过滤"},
    {"source_name": "Automotive World", "source_type": "RSS", "feed_url": "https://www.automotiveworld.com/feed/",
     "homepage_url": "https://www.automotiveworld.com", "category": "MFG", "priority": 3,
     "collection_method": "RSS", "language": "en", "access_status": "OK",
     "notes": "汽车制造工程媒体"},
]

# 用户提供名称的微信公众号观察清单：账号ID/接口均未验证，绝不伪造采集结果
WECHAT_WATCHLIST = [
    "AI汽车制造业", "未来机工所", "驱动视界", "EDC电驱未来", "电动车千人会", "智享新动力",
    "NE时代新能源", "智能制造之家", "机床那座城", "旺财电机与电控", "压铸WEEKLY",
]


def seed_sources(db: Session):
    for cfg in PRESET_SOURCES:
        if not db.scalar(select(Source).where(Source.source_name == cfg["source_name"])):
            db.add(Source(enabled=True, **cfg))
    for name in WECHAT_WATCHLIST:
        if not db.scalar(select(Source).where(Source.source_name == name)):
            db.add(Source(
                source_name=name, source_type="WECHAT_MP", account_id="", homepage_url="", feed_url="",
                category="", priority=2, enabled=True, collection_method="MANUAL_URL",
                access_status="NEEDS_USER_LINK", language="zh",
                notes="用户提供名称，官方账号ID与文章接口未验证。当前来源暂不支持自动采集，需要用户提供文章链接（公众号文章页公开URL可导入）。"))
    db.commit()


def seed_customers(db: Session):
    for c in CUST_KB["customers"]:
        existing = db.scalar(select(Customer).where(Customer.name == c["name"]))
        if existing:
            # 已有客户：补充sector分组与新增别名（不覆盖用户已编辑的其他字段）
            if not existing.sector and c.get("sector"):
                existing.sector = c["sector"]
            have = {a.alias for a in db.scalars(select(CustomerAlias).where(CustomerAlias.customer_id == existing.id)).all()}
            for alias in c.get("aliases", []):
                if alias not in have:
                    db.add(CustomerAlias(customer_id=existing.id, alias=alias))
            continue
        cust = Customer(
            name=c["name"], priority=c.get("priority", 3), sector=c.get("sector", ""),
            business_domain=c.get("domain", ""), products=c.get("products", []),
            factories=[], technologies=[], processes=[],
            existing_standards=c.get("standards", ""),
            notes="预置观察客户。工厂信息需用户核实后添加，系统不自动生成工厂。",
        )
        db.add(cust)
        db.flush()
        for alias in c.get("aliases", []):
            db.add(CustomerAlias(customer_id=cust.id, alias=alias))
    db.commit()