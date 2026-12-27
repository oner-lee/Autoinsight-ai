"""抽取式摘要：不调用大模型。基于导语+关键句+关键词权重的段落/句子评分。
正文不可用时只使用真实获取的标题/描述，绝不编造内容。"""
import re

_SENT_SPLIT = re.compile(r"(?<=[。！？!?；;])|(?<=\.)\s+(?=[A-Z])|\n+")

# 高价值句子线索（投资/制造相关句优先）
_HIGH_VALUE = ["投资", "亿元", "投产", "量产", "扩建", "扩产", "新建", "开工", "奠基", "招标", "采购",
               "产线", "生产线", "工厂", "产能", "设备", "装配", "自动化", "数字化", "改造", "升级",
               "invest", "plant", "factory", "production", "capacity", "million", "billion", "expand",
               "launch", "assembly", "manufactur", "equipment", "line"]


def split_sentences(text: str) -> list[str]:
    parts = [p.strip() for p in _SENT_SPLIT.split(text) if p and p.strip()]
    return [p for p in parts if len(p) >= 8]


def _sentence_score(sent: str, idx: int, total: int, keywords: list[str]) -> float:
    score = 0.0
    low = sent.lower()
    # 导语位置加权
    if idx == 0:
        score += 3.0
    elif idx < 3:
        score += 1.5
    # 高价值线索
    score += sum(1.2 for k in _HIGH_VALUE if k in low)
    # 分析关键词命中
    score += sum(1.0 for k in keywords if k.lower() in low)
    # 数字（金额/产能）
    if re.search(r"\d+(\.\d+)?\s*(亿|万|%|GW|GWh|万辆|万台|万台套|billion|million)", sent):
        score += 2.0
    # 长度适中
    if 20 <= len(sent) <= 150:
        score += 0.5
    if len(sent) > 300:
        score -= 1.0
    return score


def extractive_summary(title: str, content: str, feed_description: str = "",
                       keywords: list[str] | None = None, max_chars: int = 200) -> tuple[str, str]:
    """返回(summary, method)。method: EXTRACTIVE/FEED_DESC/NONE"""
    keywords = keywords or []
    text = (content or "").strip()
    if text and len(text) >= 60:
        sents = split_sentences(text)
        if sents:
            scored = sorted(
                ((_sentence_score(s, i, len(sents), keywords), i, s) for i, s in enumerate(sents)),
                key=lambda x: (-x[0], x[1]),
            )
            picked = []
            total_len = 0
            for sc, i, s in scored[:6]:
                if sc <= 0 and picked:
                    break
                if total_len + len(s) > max_chars and picked:
                    continue
                picked.append((i, s))
                total_len += len(s)
                if total_len >= max_chars * 0.8:
                    break
            picked.sort(key=lambda x: x[0])
            summary = "".join(s for _, s in picked)[:max_chars + 60]
            if summary:
                return summary, "EXTRACTIVE"
    # 正文不可用：只用RSS真实描述
    desc = (feed_description or "").strip()
    desc = re.sub(r"<[^>]+>", "", desc).strip()
    if desc and desc != title:
        return desc[:max_chars + 60], "FEED_DESC"
    return "", "NONE"