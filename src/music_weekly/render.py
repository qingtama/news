"""把 Article 列表渲染为 Markdown 文章。"""
from __future__ import annotations

from collections import OrderedDict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import List, Optional

from .models import Article

CATEGORY_ORDER = ["新专辑", "巡演", "榜单", "华语", "人物", "讣告", "行业"]
CATEGORY_EMOJI = {
    "新专辑": "🎵",
    "巡演": "🎤",
    "榜单": "📈",
    "华语": "🀄",
    "人物": "🌟",
    "讣告": "🕊️",
    "行业": "💼",
}
WEEKDAYS = ["一", "二", "三", "四", "五", "六", "日"]


def _date_range() -> str:
    """本周报覆盖的时间范围：上周二 ~ 本周一。"""
    now = datetime.now(timezone.utc)
    end = now
    start = end - timedelta(days=7)
    return f"{start.year}年{start.month}月{start.day}日 – {end.year}年{end.month}月{end.day}日"


def _issue_id() -> str:
    now = datetime.now(timezone.utc)
    return now.strftime("%Y-%m-%d")


def _escape(s: str) -> str:
    return (s or "").replace("[", "\\[").replace("]", "\\]").replace("\n", " ")


def _group_by_category(articles: List[Article]) -> "OrderedDict[str, List[Article]]":
    groups: "OrderedDict[str, List[Article]]" = OrderedDict()
    for cat in CATEGORY_ORDER:
        items = [a for a in articles if a.category == cat]
        if items:
            groups[cat] = items
    # 未归类的放最后
    for a in articles:
        if a.category not in CATEGORY_ORDER:
            groups.setdefault("其他", []).append(a)
    return groups


def render(
    articles: List[Article],
    cover_path: Optional[str],
    issue_id: Optional[str] = None,
) -> str:
    issue_id = issue_id or _issue_id()
    lines: List[str] = []
    lines.append(f"# 本周音乐资讯 · {issue_id}")
    lines.append("")
    lines.append(f"> 覆盖时间：{_date_range()}　｜　共 {len(articles)} 条　｜　由 AI 自动整理自 Billboard、Rolling Stone、Pitchfork 等公开 RSS 源")
    lines.append("")
    if cover_path:
        lines.append(f"![本周封面]({cover_path})")
        lines.append("")

    # 导读：列出全部条目，按分类分组
    lines.append("## 本周速览")
    lines.append("")
    groups = _group_by_category(articles)
    for cat, items in groups.items():
        emoji = CATEGORY_EMOJI.get(cat, "📌")
        for a in items:
            lines.append(f"- {emoji} {_escape(a.headline or a.title)}")
    lines.append("")

    # 正文
    lines.append("---")
    lines.append("")
    for cat, items in groups.items():
        emoji = CATEGORY_EMOJI.get(cat, "📌")
        lines.append(f"## {emoji} {cat}")
        lines.append("")
        for a in items:
            lines.append(f"### {_escape(a.headline or a.title)}")
            lines.append("")
            if a.local_image:
                lines.append(f"![{ _escape(a.headline or a.title)}]({a.local_image})")
                lines.append("")
            lines.append(_escape(a.llm_summary or a.summary))
            lines.append("")
            meta = [f"来源：[{a.source}]({a.url})"]
            if a.tags:
                meta.append("标签：" + " ".join(f"`{t}`" for t in a.tags))
            lines.append("　".join(meta))
            lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("*本文由 AI 自动整理生成，内容版权归原作者及各媒体所有，请以原文链接为准。*")
    return "\n".join(lines) + "\n"


def write_article(markdown: str, output_root: Path, issue_id: str) -> Path:
    issue_dir = output_root / issue_id
    issue_dir.mkdir(parents=True, exist_ok=True)
    path = issue_dir / "index.md"
    path.write_text(markdown, encoding="utf-8")
    return path
