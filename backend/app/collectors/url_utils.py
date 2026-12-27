"""URL规范化与真实发布时间解析。绝不把抓取时间当发布时间。"""
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

_TRACKING_PARAMS = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
                    "spm", "from", "source", "ref", "refer", "share_token", "scene", "srcid",
                    "sharer_shareinfo", "sharer_shareinfo_first", "exportkey", "chksm", "mpshare"}


def normalize_url(url: str) -> str:
    url = (url or "").strip()
    if not url:
        return ""
    parts = urlsplit(url)
    scheme = "https" if parts.scheme in ("http", "https") else parts.scheme
    netloc = parts.netloc.lower().removeprefix("www.")
    path = parts.path.rstrip("/") or "/"
    query_pairs = [(k, v) for k, v in parse_qsl(parts.query) if k.lower() not in _TRACKING_PARAMS]
    query = urlencode(sorted(query_pairs))
    return urlunsplit((scheme, netloc, path, query, ""))


# 从URL路径提取日期，如 /2026/12/21/ 或 /2026-12/21/ 或 /20261221/
_URL_DATE_PATTERNS = [
    re.compile(r"/(20\d{2})/(\d{1,2})/(\d{1,2})/"),
    re.compile(r"/(20\d{2})-(\d{1,2})/(\d{1,2})/"),
    re.compile(r"/(20\d{2})(\d{2})(\d{2})"),
    re.compile(r"/(20\d{2})/(\d{2})-(\d{2})/"),
]


def date_from_url(url: str) -> datetime | None:
    for pat in _URL_DATE_PATTERNS:
        m = pat.search(url)
        if m:
            try:
                y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
                if 1 <= mo <= 12 and 1 <= d <= 31:
                    return datetime(y, mo, d, tzinfo=timezone.utc)
            except ValueError:
                pass
    return None


def parse_pub_date(value) -> datetime | None:
    """解析RSS/HTML中的发布时间。无法确认返回None（上层标记UNKNOWN_DATE）。"""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, (tuple, list)) and len(value) >= 6:
        try:
            return datetime(*value[:6], tzinfo=timezone.utc)
        except (ValueError, TypeError):
            return None
    s = str(value).strip()
    if not s:
        return None
    # RFC822 (RSS pubDate)
    try:
        dt = parsedate_to_datetime(s)
        if dt:
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except (ValueError, TypeError, IndexError):
        pass
    # ISO8601
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        pass
    # 中文常见格式
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d", "%Y年%m月%d日 %H:%M", "%Y年%m月%d日"):
        try:
            return datetime.strptime(s[:len(fmt) + 6].strip(), fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


# HTML中的发布时间元信息
_HTML_DATE_RES = [
    re.compile(r'property=["\']article:published_time["\']\s+content=["\']([^"\']+)'),
    re.compile(r'content=["\']([^"\']+)["\']\s+property=["\']article:published_time["\']'),
    re.compile(r'"datePublished"\s*:\s*"([^"]+)"'),
    re.compile(r'name=["\'](?:pubdate|publishdate|weibo:\s*article:create_at|apub:time)["\']\s+content=["\']([^"\']+)'),
    re.compile(r'(20\d{2}[-/年]\d{1,2}[-/月]\d{1,2}日?\s*\d{0,2}:?\d{0,2})'),
]


def date_from_html(html: str) -> datetime | None:
    for pat in _HTML_DATE_RES[:4]:
        m = pat.search(html)
        if m:
            dt = parse_pub_date(m.group(1))
            if dt:
                return dt
    return None