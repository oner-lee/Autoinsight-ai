# -*- coding: utf-8 -*-
"""一次性数据清理：删除e2e残留测试文章与HTML标题污染文章。"""
import httpx

c = httpx.Client(base_url="http://127.0.0.1:8301", timeout=30)
items = c.get("/api/articles", params={"page_size": 200, "group_events": False}).json()["items"]
for a in items:
    if a["source_name"] == "手动导入测试":
        print("del test:", a["id"], c.delete(f"/api/articles/{a['id']}").json())
    elif "<a href" in a["title"] or a["title"].lstrip().startswith("<"):
        print("del html-title:", a["title"][:60], c.delete(f"/api/articles/{a['id']}").json())
print("remaining:", c.get("/api/stats").json()["total_articles"])