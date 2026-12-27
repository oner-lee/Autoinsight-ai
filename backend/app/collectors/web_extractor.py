"""公开网页正文提取（合法访问，不绕过任何访问控制/登录/付费墙）。"""
import re
import httpx
from bs4 import BeautifulSoup
from ..config import settings
from .url_utils import date_from_html, parse_pub_date

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"


def fetch_page(url: str) -> tuple[str, int]:
    resp = httpx.get(url, timeout=settings.collect_timeout, follow_redirects=True,
                     headers={"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"})
    resp.raise_for_status()
    return resp.text, resp.status_code


def extract_article(html: str, url: str = "") -> dict:
    """返回 {title, author, published_at, text, site_name}。提取失败时text为空。"""
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "nav", "header", "footer", "aside", "form", "noscript", "iframe"]):
        tag.decompose()

    title = ""
    og_title = soup.find("meta", property="og:title")
    if og_title and og_title.get("content"):
        title = og_title["content"].strip()
    elif soup.title:
        title = soup.title.get_text().strip()
    h1 = soup.find("h1")
    if h1 and len(h1.get_text().strip()) > 5:
        title = h1.get_text().strip()

    author = ""
    meta_author = soup.find("meta", attrs={"name": "author"})
    if meta_author and meta_author.get("content"):
        author = meta_author["content"].strip()

    site_name = ""
    og_site = soup.find("meta", property="og:site_name")
    if og_site and og_site.get("content"):
        site_name = og_site["content"].strip()

    published = date_from_html(html)
    if not published:
        time_tag = soup.find("time")
        if time_tag:
            published = parse_pub_date(time_tag.get("datetime") or time_tag.get_text())

    # 微信文章特殊处理（公开可访问的文章页）
    text = ""
    if "mp.weixin.qq.com" in url:
        content_div = soup.find(id="js_content")
        if content_div:
            text = content_div.get_text("\n", strip=True)
        if not author:
            author_el = soup.find(id="js_name") or soup.find(class_="rich_media_meta_nickname")
            if author_el:
                author = author_el.get_text().strip()
        if not published:
            m = re.search(r"var\s+(?:ct|createTime)\s*=\s*['\"]?(\d{10})", html)
            if m:
                from datetime import datetime, timezone
                published = datetime.fromtimestamp(int(m.group(1)), tz=timezone.utc)
            else:
                m2 = re.search(r"publish_time\s*=\s*['\"]([^'\"]+)", html)
                if m2:
                    published = parse_pub_date(m2.group(1))

    if not text:
        # 通用：找最长的正文容器
        candidates = []
        for sel in ["article", "div.article-content", "div#content", "div.post_text", "div.content",
                    "div.article", "div#articleContent", "div.detail_content", "main"]:
            for el in soup.select(sel):
                t = el.get_text("\n", strip=True)
                if len(t) > 150:
                    candidates.append((len(t), t))
        if not candidates:
            # 段落聚合
            paras = [p.get_text(strip=True) for p in soup.find_all("p")]
            paras = [p for p in paras if len(p) > 30]
            if paras:
                joined = "\n".join(paras)
                if len(joined) > 150:
                    candidates.append((len(joined), joined))
        if candidates:
            candidates.sort(key=lambda x: -x[0])
            text = candidates[0][1]

    # 清理多余空行
    text = re.sub(r"\n{3,}", "\n\n", text or "")
    return {"title": title, "author": author, "published_at": published, "text": text[:20000], "site_name": site_name}


def fetch_and_extract(url: str) -> dict:
    html, status = fetch_page(url)
    data = extract_article(html, url)
    data["http_status"] = status
    return data