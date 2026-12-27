# -*- coding: utf-8 -*-
"""端到端 API 实测脚本（对运行中的后端执行，验证验收标准）。
运行：python tests/e2e_test.py  （默认 http://127.0.0.1:8301）
"""
import sys
import time
import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8301"
c = httpx.Client(base_url=BASE, timeout=60)
results = []


def check(name, ok, detail=""):
    results.append((name, ok, detail))
    print(("PASS" if ok else "FAIL"), name, "-", detail)


def safe_body(r):
    try:
        return str(r.json())[:160]
    except Exception:
        return r.text[:160]


# 1. 健康 + 库内真实新闻
h = c.get("/api/health").json()
check("后端健康", h["status"] == "ok", f"articles={h['article_count']}")
arts = c.get("/api/articles", params={"page_size": 5}).json()
check("新闻列表", arts["total"] > 0, f"total={arts['total']}")
first = arts["items"][0]
aid = first["id"]

# 2. 分类筛选
for cat in ("EDRIVE", "ICE", "INVEST"):
    r = c.get("/api/articles", params={"category": cat, "page_size": 3}).json()
    check(f"分类筛选 {cat}", isinstance(r["items"], list), f"count={r['total']}")

# 3. 搜索
r = c.get("/api/articles", params={"q": "电池", "page_size": 3}).json()
check("搜索(电池)", isinstance(r["items"], list), f"count={r['total']}")
r = c.get("/api/articles", params={"q": "BYD", "page_size": 3}).json()
check("搜索(BYD)", isinstance(r["items"], list), f"count={r['total']}")

# 4. 收藏 / 取消
r = c.post(f"/api/articles/{aid}/bookmark").json()
check("收藏", r.get("bookmarked") is True, str(r))
bm = c.get("/api/articles", params={"bookmarked": "true"}).json()
check("收藏列表", bm["total"] >= 1, f"total={bm['total']}")
c.post(f"/api/articles/{aid}/bookmark")  # 还原

# 5. 手动文本导入（手机导入路径）
r = c.post("/api/import/text", json={
    "title": "玉柴新建电驱装配线项目启动招标 采购自动化装配与EOL测试设备",
    "content": "玉柴宣布在玉林新建电驱总成装配线，规划年产能20万台，招标内容包括自动化装配设备、拧紧系统、EOL测试台架与产线数据采集系统。项目预计2027年投产。",
    "source_name": "手动导入测试",
    "tags": ["玉柴", "e2e"],
    "note": "e2e测试数据（非真实新闻，验证后删除）",
}).json()
imp_id = r.get("article", {}).get("id")
check("手动文本导入", r.get("status") == "NEW" and imp_id, f"id={imp_id} score={r.get('article', {}).get('score')}")
detail = c.get(f"/api/articles/{imp_id}").json()
check("导入文章可解释评分", detail.get("score_breakdown") is not None and detail["score"] >= 60,
      f"score={detail['score']} breakdown_keys={list((detail.get('score_breakdown') or {}).keys())}")
check("导入文章客户识别", "玉柴" in (detail.get("customers") or []),
      str(detail.get("customers")))

# 6. URL 导入（真实公开文章）
# 从库内取一条有真实URL的文章测试导入去重路径
real_url = next((a["url"] for a in c.get("/api/articles", params={"page_size": 20}).json()["items"]
                 if a.get("url", "").startswith("http")), "")
r = c.post("/api/import/url", json={"url": real_url})
check("URL导入(已存在→DUPLICATE)", r.status_code == 200 and r.json().get("status") == "DUPLICATE",
      f"status={r.status_code} body={safe_body(r)}")

# 7. 重复导入幂等
r2 = c.post("/api/import/text", json={
    "title": "玉柴新建电驱装配线项目启动招标 采购自动化装配与EOL测试设备",
    "content": "玉柴宣布在玉林新建电驱总成装配线，规划年产能20万台。",
    "source_name": "手动导入测试",
}).json()
check("重复导入去重", r2.get("status") == "DUPLICATE", str(r2.get("status")))

# 8. 机会创建 + 状态保护 + 导出
opp_payload = {
    "name": "玉柴玉林电驱装配线自动化", "customer": "玉柴",
    "factory": "玉林（待核实）", "process": "电驱总成装配",
    "article_id": imp_id, "stage": "POTENTIAL_LEAD", "origin": "AI_INFERENCE",
    "automation_needs": ["装配自动化", "拧紧", "EOL测试", "数据采集"],
    "candidate_solutions": ["SICAR（候选）", "SIMATIC", "WinCC Unified"],
    "suggested_action": "联系玉柴工艺部门确认招标范围",
}
r = c.post("/api/opportunities", json=opp_payload)
opp = r.json()
oid = opp.get("id")
check("机会创建", r.status_code == 200 and oid, f"id={oid} stage={opp.get('stage')}")
check("机会计数入统计", c.get("/api/stats").json()["open_opportunities"] >= 1, "")
r = c.put(f"/api/opportunities/{oid}", json={**opp_payload, "stage": "NEEDS_VERIFICATION", "notes": "等待招标公告原文"})
check("机会状态更新", r.json().get("stage") == "NEEDS_VERIFICATION", str(r.json().get("stage")))
r = c.put(f"/api/opportunities/{oid}", json={**opp_payload, "stage": "CONFIRMED_PROJECT", "origin": "AI_INFERENCE"})
j = r.json()
check("确认升级标记USER_CONFIRMED+证据", j.get("origin") == "USER_CONFIRMED"
      and any(e["type"] == "USER_CONFIRMED" for e in j.get("evidence", [])), str(j.get("origin")))
r = c.get("/api/opportunities/export", params={"format": "csv"})
check("CSV导出", r.status_code == 200 and "玉柴" in r.text, f"bytes={len(r.content)}")
r = c.get("/api/opportunities/export", params={"format": "md"})
check("Markdown导出", r.status_code == 200 and "##" in r.text, f"bytes={len(r.content)}")

# 9. 客户模块
cus = c.get("/api/customers").json()
check("客户观察清单≥120家", len(cus) >= 120, f"count={len(cus)}")
sectors = {x.get("sector") for x in cus}
check("客户行业分组齐全", {"OEM", "EDRIVE", "ICE", "CHASSIS", "AXIAL", "MFG"} <= sectors, str(sorted(sectors)))
axial = c.get("/api/customers", params={"sector": "AXIAL"}).json()
check("轴向磁通分组筛选", len(axial) >= 5 and all(x["sector"] == "AXIAL" for x in axial), f"count={len(axial)}")
yc = next((x for x in cus if x["name"] == "玉柴"), None)
if yc:
    ca = c.get(f"/api/customers/{yc['id']}/articles").json()
    check("客户历史新闻", isinstance(ca, (list, dict)), f"type={type(ca).__name__}")

# 10. 深度研究（无搜索服务 → LIMITED，不虚构）
r = c.post("/api/research", params={"article_id": imp_id}).json()
tid = r.get("task_id")
check("研究任务创建", tid is not None, str(r)[:120])
final = None
for _ in range(30):
    time.sleep(1)
    t = c.get(f"/api/research/tasks/{tid}").json()
    if t.get("status") in ("DONE", "LIMITED", "FAILED"):
        final = t
        break
check("研究任务完成", final is not None and final["status"] in ("DONE", "LIMITED"),
      f"status={final and final.get('status')}")
tl = c.get("/api/research/tasks").json()
mine = next((x for x in tl if x["id"] == tid), None)
rid = mine and mine.get("report_id")
check("研究报告生成", rid is not None, str(mine)[:120])
if rid:
    rep = c.get(f"/api/research/reports/{rid}").json()
    md = rep.get("markdown", "")
    check("报告含研究受限声明", ("受限" in md) or rep.get("search_available"), md[:80].replace("\n", " "))
    check("报告11节结构", md.count("## ") >= 10 or "十一" in md, f"sections~{md.count('## ')}")
    check("报告含拜访问题", "拜访" in md, "")

# 11. 每日简报生成
r = c.post("/api/briefings/generate")
check("简报生成", r.status_code == 200, str(r.json())[:120])
bl = c.get("/api/briefings").json()
check("简报列表", len(bl) >= 1, f"count={len(bl)}")
if bl:
    b = c.get(f"/api/briefings/{bl[0]['date']}").json()
    md = b.get("markdown", "")
    check("简报六节内容", all(k in md for k in ("值得关注", "客户", "机会")), f"len={len(md)}")
    r = c.get(f"/api/briefings/{bl[0]['date']}/markdown")
    check("简报Markdown导出", r.status_code == 200 and "#" in r.text, f"bytes={len(r.content)}")

# 12. 采集日志 + 幂等（重复触发采集不产生重复新闻）
before = c.get("/api/stats").json()["total_articles"]
jobs_before = c.get("/api/jobs", params={"limit": 200}).json()
job_count_before = len(jobs_before)
max_id_before = max((j["id"] for j in jobs_before), default=0)
r = c.post("/api/collect", params={"window_hours": 24})
check("手动采集触发", r.status_code == 200, str(r.json())[:100])
for _ in range(120):
    time.sleep(2)
    jl = c.get("/api/jobs", params={"limit": 200}).json()
    # 18个来源全部完成（7 RSS + 11 公众号SKIPPED）且无RUNNING
    if len(jl) >= job_count_before + 18 and all(j["status"] != "RUNNING" for j in jl[:20]):
        break
after = c.get("/api/stats").json()["total_articles"]
check("采集幂等(无重复暴涨)", after - before < 30, f"before={before} after={after}")
jl = c.get("/api/jobs").json()
check("采集日志存在", len(jl) > 0, f"jobs={len(jl)} latest={jl[0]['status'] if jl else '-'}")
new_jobs = [j for j in c.get("/api/jobs", params={"limit": 200}).json() if j["id"] > max_id_before]
dup_total = sum(j["duplicates"] for j in new_jobs)
check("重复采集识别DUPLICATE", dup_total > 0, f"duplicates={dup_total} jobs={len(new_jobs)}")

# 13. 来源管理
sl = c.get("/api/sources").json()
wechat = [s for s in sl if s.get("source_type") == "WECHAT_MP"]
check("11个公众号观察清单", len(wechat) == 11, f"wechat={len(wechat)}")
check("公众号标记需用户链接", all(s.get("access_status") in ("NEEDS_USER_LINK", "UNVERIFIED", "OK") for s in wechat),
      str({s.get("access_status") for s in wechat}))

# 14. 清理测试数据（避免虚构新闻长期留存于真实新闻库）
if oid:
    c.delete(f"/api/opportunities/{oid}")
if imp_id:
    r = c.delete(f"/api/articles/{imp_id}")
    check("测试文章清理", r.status_code == 200, f"status={r.status_code}")

print()
n_pass = sum(1 for _, ok, _ in results if ok)
print(f"===== E2E: {n_pass}/{len(results)} PASS =====")
for name, ok, detail in results:
    if not ok:
        print("FAILED:", name, detail)
sys.exit(0 if n_pass == len(results) else 1)