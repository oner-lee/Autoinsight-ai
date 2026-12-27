# -*- coding: utf-8 -*-
"""对全部存量文章重跑规则分析（知识库更新后使用），并验证修复点。"""
import httpx

c = httpx.Client(base_url="http://127.0.0.1:8301", timeout=60)
items = c.get("/api/articles", params={"page_size": 200, "group_events": False}).json()["items"]
for a in items:
    c.post(f"/api/articles/{a['id']}/reanalyze")
print("reanalyzed:", len(items))

# 验证1：中文客户名搜索
r = c.get("/api/articles", params={"q": "比亚迪"}).json()
print("search 比亚迪:", r["total"], "(expect >0)")
# 验证2：耳机不再误分类EDRIVE
r = c.get("/api/articles", params={"q": "VGN"}).json()
for a in r["items"]:
    print("VGN categories:", a["categories"], "(expect no EDRIVE)")
# 验证3：简报重新生成（无空链接）
c.post("/api/briefings/generate")
b = c.get("/api/briefings/2026-12-21").json()
print("briefing empty links:", b["markdown"].count("]()"), "(expect 0)")