"""初筛：按时间过滤、关键词打分、去重、排序取 Top N。"""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Dict, List

from .config import Config
from .models import Article


def _norm_title(t: str) -> str:
    """标题归一化，用于跨源去重。"""
    t = t.lower()
    t = re.sub(r"[^\w\s\u4e00-\u9fff]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


STOP_WORDS = {
    "the", "a", "an", "and", "or", "of", "in", "on", "at", "to", "for",
    "is", "are", "was", "were", "be", "new", "announces", "announce",
    "announced", "shares", "share", "shared", "release", "releases",
    "released", "video", "song", "track", "album", "ep", "single",
    "music", "watch", "listen", "listen to", "debut", "tour", "says",
    "talks", "reveals", "why", "how", "what", "his", "her", "their",
    "with", "over", "after", "before", "from", "into", "about", "its",
    "this", "that", "will", "has", "have", "had", "not", "but", "as",
    "official", "version", "drops", "drop", "dropped", "unveils", "out",
    "now", "exclusive", "interview", "review", "photos", "see", "full",
    "lineup", "details", "here", "all", "best", "most", "more",
    "launches", "launch", "launched", "opens", "opened", "teams", "team",
    "up", "performs", "performed", "performs", "hits", "hit", "takes",
    "stage", "brings", "bring", "joins", "joined", "hosts", "hosted",
    "celebrates", "celebrated", "honors", "honored", "pays", "tribute",
    "remember", "remembers", "remembered", "dead", "dies", "died",
    "thanks", "thanksgiving", "christmas", "holiday", "nfl", "nba",
    "awards", "award", "show", "night", "day", "week", "year",
}


def _tokens(t: str) -> set:
    return {w for w in _norm_title(t).split() if w not in STOP_WORDS and len(w) > 1}


def _proper_nouns(text: str) -> set:
    """提取摘要中的专有名词（首字母大写的词，不在句首），作为实体指纹。"""
    words = re.findall(r"\b[A-Z][a-zA-Z']{2,}\b", text)
    common = {"The", "This", "That", "Monday", "Tuesday", "Wednesday", "Thursday",
              "Friday", "Saturday", "Sunday", "January", "February", "March", "April",
              "May", "June", "July", "August", "September", "October", "November",
              "December", "Billboard", "Rolling", "Stone", "Pitchfork", "NME",
              "Stereogum", "Getty", "Images", "Photo", "Read", "Watch", "Listen",
              "According", "Earlier", "Last", "Year", "Week", "Music", "Apple",
              "Spotify", "Amazon"}
    return {w.lower() for w in words if w not in common}


def fingerprint(a: Article) -> set:
    """一篇文章的身份指纹：标题实词 + 摘要中的专有名词。"""
    return _tokens(a.title) | _proper_nouns(a.summary or "")


def is_similar(a: Article, b: Article) -> bool:
    """同一事件的判定，满足任一即可：
    1. 标题词集 Jaccard > 0.5
    2. 标题实词有 ≥2 个相同（人名/作品名等核心词重合）
    3. 指纹重合度 > 0.4 且至少共享 3 个词
    """
    ta, tb = _tokens(a.title), _tokens(b.title)
    if ta and tb:
        inter, union = len(ta & tb), len(ta | tb)
        if union and inter / union > 0.5:
            return True
        # 两个短标题共享 ≥3 个实词，视为同一事件（只共享艺人名不够）
        if len(ta & tb) >= 3 and len(ta) <= 7 and len(tb) <= 7:
            return True
    fa, fb = fingerprint(a), fingerprint(b)
    if fa and fb:
        inter, union = len(fa & fb), len(fa | fb)
        if len(fa & fb) >= 4 and inter / union > 0.4:
            return True
    return False


def dedupe(articles: List[Article]) -> List[Article]:
    """跨源去重：同一事件保留 source_weight 最高的一条。"""
    kept: List[Article] = []
    for a in sorted(articles, key=lambda x: -x.source_weight):
        if any(is_similar(a, k) for k in kept):
            print(f"[dedupe] skip duplicate: {a.title[:60]}")
            continue
        kept.append(a)
    return kept


def score_article(a: Article, cfg: Config) -> float:
    text = f"{a.title} {a.summary}".lower()
    score = 0.0
    for _, words in cfg.keywords.items():
        for w in words:
            # 英文关键词按词边界匹配，中文直接子串
            if re.search(r"\w" , w) and not re.search(r"[\u4e00-\u9fff]", w):
                if re.search(rf"\b{re.escape(w)}\b", text):
                    score += 1.0
            else:
                if w in text:
                    score += 1.0
    # 标题命中权重更高
    title = a.title.lower()
    for _, words in cfg.keywords.items():
        for w in words:
            if re.search(r"[\u4e00-\u9fff]", w):
                if w in title:
                    score += 1.0
            elif re.search(rf"\b{re.escape(w)}\b", title):
                score += 1.0
    # 优先有图
    if a.image_url:
        score += 2.0
    return score * a.source_weight


def select(
    articles: List[Article],
    cfg: Config,
    now: Optional[datetime] = None,
) -> List[Article]:
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(days=cfg.days)

    # 1. 时间过滤 + 排除词
    pool = [a for a in articles if a.published and a.published >= cutoff]
    skipped = len(articles) - len(pool)
    if skipped:
        print(f"[select] dropped {skipped} old/unpublished entries")
    before = len(pool)
    pool = [
        a for a in pool
        if not any(w in a.title.lower() or w in a.summary.lower() for w in cfg.exclude_keywords)
    ]
    if before != len(pool):
        print(f"[select] dropped {before - len(pool)} entries by exclude_keywords")

    # 2. 打分
    for a in pool:
        a.score = score_article(a, cfg)

    # 3. 去重（按分数排序，保留高分）
    pool.sort(key=lambda x: -x.score)
    pool = dedupe(pool)

    # 4. 取 Top N
    top = pool[: cfg.top_n]
    print(f"[select] {len(top)} selected (from {len(pool)} in window)")
    return top
