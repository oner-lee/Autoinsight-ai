"""RuleBasedIntelligenceEngine：完全不依赖大模型的规则分析引擎。
分类、实体识别、工艺识别、投资信号、DI机会映射、可解释评分。
所有匹配结果均为"信号"而非已确认项目。"""
import json
import re
from pathlib import Path

KNOWLEDGE_DIR = Path(__file__).resolve().parent.parent / "knowledge"


def _load(name):
    with open(KNOWLEDGE_DIR / name, encoding="utf-8") as f:
        return json.load(f)


AUTO_KB = _load("automotive_keywords.json")
PROC_KB = _load("manufacturing_processes.json")
CUST_KB = _load("customer_aliases.json")
INVEST_KB = _load("investment_signals.json")
DI_KB = _load("siemens_di_mapping.json")

CATEGORY_NAMES = {c["code"]: c["name"] for c in AUTO_KB["categories"]}
CATEGORY_SHORT = {c["code"]: c["short"] for c in AUTO_KB["categories"]}

# 常见词歧义客户名：需汽车上下文才认定（如“理想生活”“解放日报”“长城宽带”，重复出现也不豁免）
AMBIGUOUS_NAMES = {"理想", "解放", "长城", "大陆", "东风", "三一", "红旗", "坦克品牌", "亚太", "新动力", "先导", "北自", "天奇", "时代电气", "中车", "联电", "世宝", "京西", "大族", "先导智能", "联合动力", "蜂巢", "时代汽车", "车和家", "汉风", "德龙", "乘龙", "红岩", "问界", "鸿蒙智行", "极星", "新唐山"}
# 非汽车语境短语：命中则该次匹配作废（解放日报/长城宽带/理想生活等）
FALSE_CONTEXT_PHRASES = {
    "理想": ["理想生活", "理想信念", "理想主义", "理想型"],
    "解放": ["解放日报", "解放军", "解放路", "解放思想", "解放战争", "解放区", "解放碑"],
    "长城": ["长城宽带", "长城葡萄酒", "长城人寿", "长城基金", "不到长城非好汉"],
    "大陆": ["中国大陆", "大陆地区", "大陆市场", "欧亚大陆", "大陆架"],
    "红旗": ["红旗连锁", "红旗渠", "红旗招展"],
    "亚太": ["亚太地区", "亚太经合", "亚太股市"],
}

# 高可靠来源（官方媒体/企业公告），影响可信度子项
HIGH_CREDIBILITY_SOURCES = {"新华网", "新华社", "Xinhua", "Reuters", "路透社", "中国证券报", "上海证券报", "证券时报", "工信部", "发改委"}
MEDIUM_CREDIBILITY_SOURCES = {"CnEVPost", "CarNewsChina", "Electrive", "InsideEVs", "IT之家", "盖世汽车", "第一电动", "汽车之家", "36氪"}

# 编译关键词匹配器：中文直接子串，英文用词边界避免误匹配(如YC匹配到cycle)
_ascii_re = re.compile(r"^[\x00-\x7f]+$")
_pattern_cache: dict[str, re.Pattern] = {}


def _kw_pattern(kw: str) -> re.Pattern:
    if kw not in _pattern_cache:
        if _ascii_re.match(kw):
            _pattern_cache[kw] = re.compile(r"(?<![A-Za-z0-9])" + re.escape(kw) + r"(?![A-Za-z0-9])", re.IGNORECASE)
        else:
            _pattern_cache[kw] = re.compile(re.escape(kw), re.IGNORECASE)
    return _pattern_cache[kw]


def match_keyword(text: str, kw: str) -> bool:
    return bool(_kw_pattern(kw).search(text))


def find_evidence(text: str, kw: str, width: int = 60) -> str:
    m = _kw_pattern(kw).search(text)
    if not m:
        return ""
    s = max(0, m.start() - width)
    e = min(len(text), m.end() + width)
    return ("…" if s > 0 else "") + text[s:e].replace("\n", " ").strip() + ("…" if e < len(text) else "")


def _match_any(text: str, kws: list[str]) -> list[str]:
    return [k for k in kws if match_keyword(text, k)]


def _is_ambiguous(name: str, text: str) -> bool:
    """歧义泛词（如理想/解放/长城）无汽车上下文时不认定；短ASCII缩写（YC/CAT/GM）出现≥2次可豁免。"""
    if any(p in text for p in FALSE_CONTEXT_PHRASES.get(name, [])):
        return True
    if name in AMBIGUOUS_NAMES:
        return True
    if _ascii_re.match(name) and len(name) <= 4:
        return len(_kw_pattern(name).findall(text)) < 2
    return False


class RuleEngine:
    def analyze(self, title: str, content: str, source_name: str = "", source_type: str = "") -> dict:
        """返回完整分析结果。title权重高于正文（标题命中更能代表主题）。"""
        text = f"{title}\n{content or ''}"
        title_l = title.lower()

        # 1. 分类：标题命中计3分权重，正文命中计1分，至少2分才归类
        categories = []
        category_hits = {}
        for cat in AUTO_KB["categories"]:
            title_hits = _match_any(title, cat["keywords"])
            body_hits = [k for k in _match_any(content or "", cat["keywords"]) if k not in title_hits]
            weight = len(title_hits) * 3 + min(len(body_hits), 5)
            if weight >= 2:
                categories.append(cat["code"])
                category_hits[cat["code"]] = {"keywords": (title_hits + body_hits)[:8], "weight": weight}
        # 有投资信号+行业相关时补充INVEST
        is_auto_related = bool(categories) or bool(_match_any(text, ["汽车", "automotive", "vehicle", "car ", "车企", "整车"]))
        # 短名称消歧上下文：需真实汽车领域词（排除“与汽车无关”这类否定提及）
        short_ctx = bool(categories) or bool(_match_any(text, ["automotive", "vehicle", "车企", "整车", "乘用车", "商用车", "电动车", "新能源汽车", "主机厂", "汽车零部件"])) or ("汽车" in text and "与汽车无关" not in text)

        # 2. 客户识别（别名匹配）：长名称命中即确认；歧义泛词需汽车上下文或多处出现，避免误判
        customers = []
        customer_evidence = {}
        for cust in CUST_KB["customers"]:
            names = [cust["name"]] + cust["aliases"]
            # 无上下文时跳过歧义名，继续尝试其余更具体的别名（如跳过“解放”命中“解放动力”）
            hit = next((n for n in names if match_keyword(text, n) and (short_ctx or not _is_ambiguous(n, text))), None)
            if hit is None:
                continue
            customers.append(cust["name"])
            customer_evidence[cust["name"]] = find_evidence(text, hit)

        # 3. 其他企业识别：标题命中，或正文中至少出现2次（避免附带提及误判）
        companies = []
        for name in CUST_KB["other_companies"]:
            if match_keyword(title, name) or len(_kw_pattern(name).findall(content or "")) >= 2:
                companies.append(name)
        # 客户命中的别名归并到companies展示
        for c in customers:
            if c not in companies:
                companies.append(c)
        companies = companies[:15]

        # 4. 产品/技术
        products = _match_any(text, AUTO_KB["products"])[:12]
        technologies = _match_any(text, AUTO_KB["technologies"])[:10]

        # 5. 制造工艺识别（含证据）
        processes = []
        process_evidence = {}
        for p in PROC_KB["processes"]:
            for kw in p["keywords"]:
                if match_keyword(text, kw):
                    processes.append(p["name"])
                    process_evidence[p["name"]] = find_evidence(text, kw)
                    break

        # 6. 投资信号
        signals = []
        signal_evidence = {}
        for sig in INVEST_KB["signals"]:
            names = [sig["keyword"]] + sig["aliases"]
            for n in names:
                if match_keyword(text, n):
                    signals.append({"signal": sig["keyword"], "level": sig["level"], "weight": sig["weight"], "reason": sig["reason"]})
                    signal_evidence[sig["keyword"]] = find_evidence(text, n)
                    break
        has_strong_signal = any(s["level"] == "STRONG" for s in signals)
        if signals and is_auto_related and "INVEST" not in categories:
            categories.append("INVEST")
            category_hits["INVEST"] = {"keywords": [s["signal"] for s in signals], "weight": 99}

        # 7. 紧迫性
        urgency = 0
        urgency_reason = "无明确时间信息"
        for u in INVEST_KB["urgency_keywords"]:
            for n in [u["keyword"]] + u["aliases"]:
                if match_keyword(text, n):
                    if u["score"] > urgency:
                        urgency = u["score"]
                        urgency_reason = f"命中时间线索“{n}”"
                    break

        # 8. DI机会映射（规则候选，非确认适用）
        di_opportunities = []
        for m in DI_KB["mappings"]:
            cat_hit = any(c in m["trigger_categories"] for c in categories)
            proc_hit = any(p in m["trigger_processes"] for p in processes) if m["trigger_processes"] else False
            signal_ok = has_strong_signal or not m["require_signal"]
            if cat_hit and signal_ok and (proc_hit or not m["trigger_processes"]):
                solutions = list(m["solutions"])
                note = m["note"]
                # 特殊规则：玉柴Transline优先仅限机加工场景，电驱装配线不受此限
                machining_context = ("CNC机加工" in processes or "磨削" in processes or "珩磨" in processes
                                     or ("ICE" in categories and "EDRIVE" not in categories))
                if "玉柴" in customers and "SICAR" in solutions and machining_context:
                    solutions = [s for s in solutions if s != "SICAR"]
                    if "Transline" not in solutions:
                        solutions.insert(0, "Transline(客户现有标准优先)")
                    note += " 玉柴机加工场景遵循Transline优先规则，不直接推荐SICAR替代。"
                di_opportunities.append({"need": m["need"], "solutions": solutions, "note": note, "claim_type": "REASONABLE_INFERENCE"})
        di_opportunities = di_opportunities[:5]

        # 9. 可解释评分（0-100）
        breakdown = {}
        # 制造投资信号 0-30
        inv_score = min(30, max([s["weight"] for s in signals], default=0))
        if signals and not is_auto_related:
            inv_score = min(inv_score, 8)
        breakdown["manufacturing_investment"] = {"score": inv_score, "max": 30,
            "reasons": [f"{s['signal']}: +{s['weight']} ({s['reason']})" for s in signals] or ["未命中制造投资信号关键词"]}
        # 目标客户相关性 0-20
        cust_score = 0
        cust_reasons = []
        if customers:
            top_priority = min(c["priority"] for c in CUST_KB["customers"] if c["name"] in customers)
            cust_score = 20 if top_priority == 1 else 15
            if len(customers) > 1:
                cust_score = min(20, cust_score + 2)
            cust_reasons = [f"命中观察客户: {', '.join(customers)}"]
        elif companies:
            cust_score = 5
            cust_reasons = [f"涉及行业企业但非观察客户: {', '.join(companies[:5])}"]
        else:
            cust_reasons = ["未识别到目标客户"]
        breakdown["customer_relevance"] = {"score": cust_score, "max": 20, "reasons": cust_reasons}
        # DI业务相关性 0-20
        di_score = min(20, len(di_opportunities) * 7 + (4 if processes else 0)) if di_opportunities else (4 if processes else 0)
        breakdown["di_relevance"] = {"score": di_score, "max": 20,
            "reasons": [f"规则映射候选机会: {o['need']}" for o in di_opportunities] or (["涉及制造工艺但无强投资信号，暂不映射方案"] if processes else ["未识别到DI相关需求"])}
        # 时间紧迫性 0-15
        breakdown["urgency"] = {"score": urgency, "max": 15, "reasons": [urgency_reason]}
        # 来源可靠性 0-15
        if source_type in ("MANUAL_TEXT", "MANUAL_URL", "SHARE"):
            src_score, src_reason = 8, "用户手动导入，来源可靠性待核实"
        elif any(match_keyword(source_name, s) for s in HIGH_CREDIBILITY_SOURCES):
            src_score, src_reason = 15, f"高可靠来源: {source_name}"
        elif any(match_keyword(source_name, s) for s in MEDIUM_CREDIBILITY_SOURCES):
            src_score, src_reason = 11, f"行业主流媒体: {source_name}"
        elif source_name:
            src_score, src_reason = 8, f"一般来源: {source_name}"
        else:
            src_score, src_reason = 5, "来源未知"
        breakdown["source_reliability"] = {"score": src_score, "max": 15, "reasons": [src_reason]}

        score = sum(b["score"] for b in breakdown.values())
        # 轴向磁通防过热规则：技术新颖但无量产/投资证据时封顶
        if "AXIAL" in categories and not has_strong_signal:
            if score > 59:
                breakdown["axial_cap"] = {"score": 0, "max": 0, "reasons": ["轴向磁通技术缺乏量产/投资证据，评分封顶59"]}
                score = 59

        if score >= 90:
            label = "高度关注"
        elif score >= 75:
            label = "重点跟踪"
        elif score >= 60:
            label = "行业观察"
        else:
            label = "一般资讯"

        credibility = "HIGH" if src_score >= 15 else ("MEDIUM" if src_score >= 8 else "LOW")

        return {
            "categories": categories,
            "category_hits": category_hits,
            "companies": companies,
            "customers": customers,
            "customer_evidence": customer_evidence,
            "products": products,
            "technologies": technologies,
            "processes": processes,
            "process_evidence": process_evidence,
            "investment_signals": signals,
            "signal_evidence": signal_evidence,
            "di_opportunities": di_opportunities,
            "score": score,
            "score_breakdown": breakdown,
            "importance_label": label,
            "credibility": credibility,
            "is_auto_related": is_auto_related,
        }


rule_engine = RuleEngine()