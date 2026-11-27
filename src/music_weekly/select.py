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


def _tokens(t: str) -> set:
    stop = {
        "the", "a", "an", "and", "or", "of", "in", "on", "at", "to", "for",
        "is", "are", "was", "were", "be", "new", "announces", "announce",
        "announced", "shares", "share", "shared", "release", "releases",
        "released", "video", "song", "track", "album", "ep", "single",
        "music", "watch", "listen", "listen to", "debut", "tour",
    }
    return {w for w in _norm_title(t).split() if w not in stop and len(w) > 1}


def is_similar(a: str, b: str) -> bool:
    """Jaccard 相似度 > 0.5 视为同一事件。"""
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return False
    inter = len(ta & tb)
    union = len(ta | tb)
    return union > 0 and inter / union > 0.5


def dedupe(articles: List[Article]) -> List[Article]:
    """跨源去重：同一事件保留 source_weight 最高的一条。"""
    kept: List[Article] = []
    for a in sorted(articles, key=lambda x: -x.source_weight):
        if any(is_similar(a.title, k.title) for k in kept):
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
