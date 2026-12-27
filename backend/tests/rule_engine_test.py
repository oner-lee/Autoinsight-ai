# -*- coding: utf-8 -*-
"""规则引擎单元测试（无需运行后端）：python tests/rule_engine_test.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.intelligence.rule_engine import rule_engine, CUST_KB  # noqa: E402
from app.intelligence.summarizer import extractive_summary  # noqa: E402

results = []


def check(name, ok, detail=""):
    results.append((name, ok))
    print(("PASS" if ok else "FAIL"), name, "-", detail)


# 1. 玉柴电驱新工厂：高投资信号+重点客户 → 高分
r = rule_engine.analyze(
    "玉柴新建电驱总成装配线投产 年产能20万台",
    "玉柴宣布在玉林新建电驱总成装配线正式投产，招标内容包括自动化装配设备、拧紧系统、EOL测试台架。项目规划年产能20万台。",
    "手动导入")
check("玉柴电驱新工厂高分", r["score"] >= 75, f"score={r['score']} label={r['importance_label']}")
check("分类含EDRIVE", "EDRIVE" in r["categories"], str(r["categories"]))
check("客户识别玉柴", "玉柴" in r["customers"], str(r["customers"]))
check("评分可解释5子项", set(r["score_breakdown"]) >= {"manufacturing_investment", "customer_relevance",
      "di_relevance", "urgency", "source_reliability"}, str(list(r["score_breakdown"])))
sols = " ".join(str(o) for o in r["di_opportunities"])
check("电驱装配推荐SICAR候选", "SICAR" in sols, sols[:100])

# 2. 玉柴机加工场景：优先Transline/SINUMERIK，不推荐SICAR替代
r2 = rule_engine.analyze(
    "玉柴发动机缸体机加工生产线技术改造",
    "玉柴对现有缸体机加工生产线进行技术改造，采购CNC加工中心与磨削设备，沿用现有Transline标准体系。",
    "手动导入")
sol_list2 = [s for o in r2["di_opportunities"] for s in o["solutions"]]
check("机加工推荐SINUMERIK/Transline", "SINUMERIK" in sol_list2 or "Transline" in sol_list2, str(sol_list2))
check("机加工不推荐SICAR替代", "SICAR" not in sol_list2, str(sol_list2))

# 3. 轴向磁通无量产证据：不得高分
r3 = rule_engine.analyze(
    "YASA展示新一代轴向磁通电机原型",
    "YASA在展会上展示轴向磁通电机原型，功率密度提升，尚未公布量产计划与客户项目。",
    "Electrive")
check("轴向磁通无量产≤59分", r3["score"] <= 59, f"score={r3['score']}")
check("轴向磁通独立分类", "AXIAL" in r3["categories"], str(r3["categories"]))

# 4. 无关消费电子：不入库（无分类且非汽车相关）
r4 = rule_engine.analyze(
    "VGN 周听 Turbo 头戴式耳机上架：53mm 动圈、2000mAh 电池，配三合一 RGB 底座",
    "耳机采用53mm动圈单元，2000mAh电池，支持蓝牙连接。", "IT之家")
check("耳机不误判电驱", "EDRIVE" not in r4["categories"], str(r4["categories"]))

# 5. 英文词边界：billion不触发投资
r5 = rule_engine.analyze(
    "OPPO releases motion sickness whitepaper",
    "The market is worth billion dollars. OPPO mentioned SAIC in-car display research.", "IT之家")
check("billion不触发INVEST", "INVEST" not in r5["categories"], str(r5["categories"]))

# 6. 抽取式摘要：来自原文，不编造
content = ("广西玉林讯，当地制造业发展迎来新进展。玉柴宣布新建电驱总成装配线正式投产，规划年产能20万台。"
           "该装配线包含自动化装配设备、拧紧系统与EOL测试台架，并配套产线数据采集系统。"
           "项目预计带动当地零部件产业链升级，后续还将引入更多自动化工艺。")
s, method = extractive_summary("玉柴电驱装配线投产", content)
check("摘要句来自原文", s and all(seg.strip("…") in content for seg in s.split("……") if seg), f"{method}: {s[:80]}")
s2, m2 = extractive_summary("只有标题没有正文", "")
check("无正文不编造摘要", m2 == "NONE" or len(s2) < 5, f"{m2}: {repr(s2)}")

# 7. 扩充观察清单：规模与行业分组
check("观察客户≥120家", len(CUST_KB["customers"]) >= 120, f"count={len(CUST_KB['customers'])}")
sec_count = {s: sum(1 for c in CUST_KB["customers"] if c.get("sector") == s) for s in ["EDRIVE", "ICE", "CHASSIS", "AXIAL"]}
check("四大重点行业均有覆盖", all(v >= 5 for v in sec_count.values()), str(sec_count))

# 8. 新增客户识别
r7 = rule_engine.analyze("盘毂动力轴向磁通电机产线奠基", "盘毂动力新建轴向磁通电机智能工厂，采购绕线与装配设备，规划年产能10万台。", "手动导入")
check("盘毂动力识别", "盘毂动力" in r7["customers"], str(r7["customers"]))
r8 = rule_engine.analyze("伯特利WCBS线控制动扩产", "伯特利宣布线控制动产能扩建，新建装配与测试产线。", "手动导入")
check("伯特利识别", "伯特利" in r8["customers"], str(r8["customers"]))
r9 = rule_engine.analyze("Continental unveils new brake-by-wire plant", "Continental invests in a new automotive brake-by-wire assembly line.", "Electrive")
check("大陆集团英文识别", "大陆集团" in r9["customers"], str(r9["customers"]))

# 9. 歧义泛词防误判
ra = rule_engine.analyze("理想生活家居展举办", "展会上展示了理想生活方式的家居产品。", "IT之家")
check("理想生活不误判", "理想汽车" not in ra["customers"], str(ra["customers"]))
rb = rule_engine.analyze("解放日报创刊纪念", "解放日报今日举办创刊纪念活动。", "IT之家")
check("解放日报不误判", "一汽解放" not in rb["customers"], str(rb["customers"]))
rc = rule_engine.analyze("长城宽带提速降费", "长城宽带宣布家庭宽带套餐升级。", "IT之家")
check("长城宽带不误判", "长城汽车" not in rc["customers"], str(rc["customers"]))
rd = rule_engine.analyze("理想汽车MEGA产能爬坡", "理想汽车宣布常州工厂电驱产线扩产，新能源汽车产能提升。", "CnEVPost")
check("汽车语境下理想正常识别", "理想汽车" in rd["customers"], str(rd["customers"]))

print()
n = sum(1 for _, ok in results if ok)
print(f"===== RULE ENGINE: {n}/{len(results)} PASS =====")
sys.exit(0 if n == len(results) else 1)