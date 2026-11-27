"""调用 DeepSeek 对初筛后的文章做分类、改写标题、生成中文摘要。"""
from __future__ import annotations

import json
import os
import re
from typing import List

from openai import OpenAI

from .models import Article

CATEGORIES = ["新专辑", "巡演", "榜单", "行业", "人物", "华语"]

SYSTEM_PROMPT = f"""你是一位资深音乐媒体编辑，负责编写每周音乐资讯简报。
你会收到若干条英文音乐新闻的标题和摘要，请对每一条：
1. 从以下分类中选择最合适的一个：{"、".join(CATEGORIES)}
2. 用中文写一个简洁有吸引力的标题（15~30 字），不要标题党，不要加书名号
3. 用中文写一段 60~120 字的摘要，概括核心事实（谁、做了什么、何时、关键数字），不要编造原文没有的信息
4. 给出 1~3 个标签（人名/乐队名/作品名等）

严格只输出 JSON 数组，不要任何解释，格式：
[{{"id": 0, "category": "新专辑", "headline": "...", "summary": "...", "tags": ["..."]}}]
"""


def _build_user_prompt(articles: List[Article]) -> str:
    lines = []
    for i, a in enumerate(articles):
        s = a.summary or ""
        if len(s) > 800:
            s = s[:800] + "..."
        lines.append(f"### id: {i}\n来源: {a.source}\n标题: {a.title}\n摘要: {s}\n")
    return "\n".join(lines)


def _extract_json(text: str) -> list:
    """容错解析：剥离 ```json 围栏、找第一个 [ 到最后一个 ]。"""
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.S)
    if m:
        text = m.group(1).strip()
    start, end = text.find("["), text.rfind("]")
    if start == -1 or end == -1:
        raise ValueError(f"LLM returned no JSON array: {text[:200]}")
    return json.loads(text[start : end + 1])


def summarize(
    articles: List[Article],
    api_key: str | None = None,
    model: str = "deepseek-chat",
) -> List[Article]:
    if not articles:
        return articles
    api_key = api_key or os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        raise RuntimeError("DEEPSEEK_API_KEY not set")

    client = OpenAI(api_key=api_key, base_url="https://api.deepseek.com")
    resp = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": _build_user_prompt(articles)},
        ],
        temperature=0.3,
        response_format={"type": "json_object"},
    )
    raw = resp.choices[0].message.content or ""
    data = _extract_json(raw)

    for item in data:
        idx = item.get("id")
        if not isinstance(idx, int) or not (0 <= idx < len(articles)):
            continue
        a = articles[idx]
        a.category = item.get("category", "") if item.get("category") in CATEGORIES else "行业"
        a.headline = (item.get("headline") or "").strip()
        a.llm_summary = (item.get("summary") or "").strip()
        a.tags = [str(t) for t in (item.get("tags") or [])][:3]
        if not a.headline:
            a.headline = a.title
        if not a.llm_summary:
            a.llm_summary = a.summary[:120]
    print(f"[summarize] {sum(1 for a in articles if a.llm_summary)} summarized")
    return articles
