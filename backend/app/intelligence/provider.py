"""IntelligenceProvider统一接口：RuleBasedProvider默认；LLMProvider可选增强。
LLM失败自动回退规则引擎，采集与阅读功能永不中断。"""
import json
import time
import httpx
from ..config import settings, llm_configured
from .rule_engine import rule_engine
from .summarizer import extractive_summary


class RuleBasedProvider:
    name = "RULE"

    def analyze_article(self, title: str, content: str, feed_desc: str = "",
                        source_name: str = "", source_type: str = "") -> dict:
        result = rule_engine.analyze(title, content or feed_desc, source_name, source_type)
        keywords = result["companies"] + result["products"] + result["processes"]
        summary, method = extractive_summary(title, content, feed_desc, keywords)
        result["summary"] = summary
        result["summary_method"] = method
        result["provider"] = self.name
        return result


class LLMProvider:
    """OpenAI兼容Chat Completions接口。仅在配置后启用，输出结构化JSON。"""
    name = "LLM"

    def _chat(self, system: str, user: str) -> str:
        url = settings.llm_api_base.rstrip("/") + "/chat/completions"
        resp = httpx.post(
            url,
            headers={"Authorization": f"Bearer {settings.llm_api_key}"},
            json={
                "model": settings.llm_model,
                "temperature": settings.llm_temperature,
                "max_tokens": settings.llm_max_tokens,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            },
            timeout=settings.llm_timeout,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]

    def analyze_article(self, title: str, content: str, feed_desc: str = "",
                        source_name: str = "", source_type: str = "") -> dict:
        # 先跑规则引擎作为底座（评分仍以可解释规则为准）
        base = RuleBasedProvider().analyze_article(title, content, feed_desc, source_name, source_type)
        system = (
            "你是汽车动力总成与制造自动化行业分析师，服务西门子DI业务专家。"
            "严格区分CONFIRMED_FACT/REASONABLE_INFERENCE/UNVERIFIED_HYPOTHESIS/RECOMMENDATION。"
            "禁止将推断写成事实；投资金额/产能/时间/地点等关键数据必须来自原文，无证据时标注未确认。"
            "只输出JSON，字段：summary(100-200字中文摘要), key_facts(数组,每项{text,claim_type,evidence}), "
            "manufacturing_needs(数组,字符串), di_opportunity_notes(字符串), followup_suggestions(数组,字符串)。"
        )
        body = (content or feed_desc)[:6000]
        user = f"标题：{title}\n来源：{source_name}\n正文：\n{body}"
        raw = self._chat(system, user)
        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        data = json.loads(raw)
        if data.get("summary"):
            base["summary"] = data["summary"][:400]
            base["summary_method"] = "LLM"
        base["llm_insights"] = {
            "key_facts": data.get("key_facts", []),
            "manufacturing_needs": data.get("manufacturing_needs", []),
            "di_opportunity_notes": data.get("di_opportunity_notes", ""),
            "followup_suggestions": data.get("followup_suggestions", []),
        }
        base["provider"] = self.name
        return base

    def research_report(self, article_data: dict, search_results: list[dict]) -> str:
        system = (
            "你是汽车制造行业深度研究员。基于给定新闻与检索结果撰写《行业事件深度研究报告》(Markdown)。"
            "结构：一、事件概况 二、已确认事实 三、企业与项目背景 四、可能涉及的制造工艺 五、潜在设备投资 "
            "六、可能的西门子DI机会 七、关键设备商与合作伙伴 八、尚未确认的信息 九、建议的客户拜访问题 "
            "十、下一步行动建议 十一、参考来源。每条关键事实标注来源URL。禁止编造检索结果或数据。"
        )
        user = json.dumps({"article": article_data, "search_results": search_results}, ensure_ascii=False)[:12000]
        return self._chat(system, user)


def get_provider(prefer_llm: bool = True):
    """返回当前可用Provider。未配置或调用失败时由调用方回退。"""
    if prefer_llm and llm_configured():
        return LLMProvider()
    return RuleBasedProvider()


def analyze_with_fallback(title: str, content: str, feed_desc: str = "",
                          source_name: str = "", source_type: str = "") -> tuple[dict, str, str]:
    """返回(result, provider_used, error)。LLM失败自动回退RULE。"""
    if llm_configured():
        t0 = time.time()
        try:
            return LLMProvider().analyze_article(title, content, feed_desc, source_name, source_type), "LLM", ""
        except Exception as e:
            err = f"{type(e).__name__}: {str(e)[:200]}"
            result = RuleBasedProvider().analyze_article(title, content, feed_desc, source_name, source_type)
            return result, "RULE", err
    return RuleBasedProvider().analyze_article(title, content, feed_desc, source_name, source_type), "RULE", ""