"""抓取 RSS 源，解析为 Article 列表。"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import List, Optional
from urllib.parse import urljoin

import feedparser
import httpx

from .config import Feed
from .models import Article

UA = "MusicWeeklyBot/1.0 (+https://github.com/; music news aggregator)"
TIMEOUT = 30.0


def _to_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _strip_html(text: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"</p>", "\n\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _extract_image(entry, base_url: str) -> Optional[str]:
    # 1. media:content / media:thumbnail
    for key in ("media_content", "media_thumbnail"):
        for m in entry.get(key, []) or []:
            url = m.get("url")
            if url:
                return urljoin(base_url, url)
    # 2. enclosures (podcast feeds often include cover art)
    for e in entry.get("enclosures", []) or []:
        if e.get("type", "").startswith("image/") and e.get("href"):
            return urljoin(base_url, e["href"])
    # 3. <img> in content（feedparser 可能给 list[dict] 或 str）
    for key in ("content", "summary"):
        blocks = entry.get(key, []) or []
        if isinstance(blocks, str):
            blocks = [{"value": blocks}]
        elif isinstance(blocks, dict):
            blocks = [blocks]
        for c in blocks:
            html = c.get("value", "") if isinstance(c, dict) else str(c)
            m = re.search(r'<img[^>]+src=["\']([^"\']+)["\']', html)
            if m:
                return urljoin(base_url, m.group(1))
    return None


def fetch_feed(client: httpx.Client, feed: Feed) -> List[Article]:
    try:
        r = client.get(feed.url)
        r.raise_for_status()
    except httpx.HTTPError as e:
        print(f"[fetch] {feed.name} failed: {e}")
        return []

    parsed = feedparser.parse(r.content)
    if parsed.bozo and not parsed.entries:
        print(f"[fetch] {feed.name} parse error: {parsed.bozo_exception}")
        return []

    articles: List[Article] = []
    for entry in parsed.entries:
        title = (entry.get("title") or "").strip()
        link = (entry.get("link") or "").strip()
        if not title or not link:
            continue
        summary = _strip_html(entry.get("summary", "") or "")
        published = _to_utc(
            entry.get("published_parsed") and datetime(*entry["published_parsed"][:6])
            or entry.get("updated_parsed") and datetime(*entry["updated_parsed"][:6])
            or None
        )
        articles.append(
            Article(
                title=title,
                url=link,
                source=feed.name,
                source_weight=feed.weight,
                published=published,
                summary=summary,
                image_url=_extract_image(entry, feed.url),
            )
        )
    print(f"[fetch] {feed.name}: {len(articles)} entries")
    return articles


def fetch_all(feeds: List[Feed]) -> List[Article]:
    with httpx.Client(
        headers={"User-Agent": UA},
        follow_redirects=True,
        timeout=TIMEOUT,
    ) as client:
        result: List[Article] = []
        for feed in feeds:
            result.extend(fetch_feed(client, feed))
    return result
