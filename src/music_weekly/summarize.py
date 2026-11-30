"""调用 DeepSeek 对初筛后的文章做分类、改写标题、生成中文摘要。"""
from __future__ import annotations

import json
import os
import re
from typing import List

from openai import OpenAI

from .models import Article

CATEGORIES = ["新专辑", "巡演", "榜单", "人物", "讣告", "行业", "华语"]

SYSTEM_PROMPT = f"""你是一位资深音乐媒体编辑，负责编写每周音乐资讯简报。
你会收到若干条英文音乐新闻的标题和摘要，请对每一条完成以下工作。

## 分类（只能选一个）
- 新专辑：新歌、新专辑、EP、单曲、MV、合作曲目、发行/首播/试听
- 巡演：巡演公布、演出、音乐节、驻场、票务、演唱会现场
- 榜单：排行榜成绩、流媒体纪录、销量、认证、奖项提名与获奖
- 人物：艺人个人的健康、争议、访谈观点、私人生活、纪录片/影视
- 讣告：音乐人去世、葬礼、追思、遗产处理。只要涉及某位音乐人离世就归这里
- 行业：厂牌/平台/版权/并购/人事/法律/技术/AI/商业交易
- 华语：与华语乐坛（中国大陆/港台/新马）相关的任何新闻，优先级高于其他分类

分类时看新闻的核心事件，不要被表面词带偏。
例如「某乐队在 NFL 中场秀表演」核心是演出 → 巡演；「某艺人获得某奖」→ 榜单。

## 标题
中文，15~30 字，信息完整、有吸引力，不标题党，不加书名号，不用"！"

## 摘要
中文，60~120 字，直接陈述事实：谁、做了什么、何时、关键数字/引语。
- 只写原文里有的事实，不要编造
- 禁止写"具体日期未提及""原文未说明""暂不清楚"之类的话；没信息就不写
- 禁止空话套话（如"引发了广泛关注""备受期待"）
- 艺人名首次出现用中文译名并在括号里附英文原名，之后只用中文
- 作品名保留英文原文，用《》包裹

## 去重与合并
如果多条新闻讲的是同一件事（同一首歌、同一场演出、同一次访谈/上同一个节目被拆成多篇），
只保留信息最全的一条，其余条目输出 {{"id": N, "duplicate_of": 保留条的 id}}。
合并后把被合并条目里的独有信息补进保留条的摘要。

## 标签
1~3 个，用英文原名（人名/乐队名/作品名），便于检索。

严格只输出一个 JSON 对象，不要任何解释，顶层只有一个 items 数组：
{{"items": [
  {{"id": 0, "category": "新专辑", "headline": "...", "summary": "...", "tags": ["..."]}},
  {{"id": 3, "duplicate_of": 0}}
]}}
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
    """容错解析：剥离 ```json 围栏；接受 {"items": [...]} 或裸数组 [...]。"""
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.S)
    if m:
        text = m.group(1).strip()
    start = min((i for i in (text.find("["), text.find("{")) if i != -1), default=-1)
    if start == -1:
        raise ValueError(f"LLM returned no JSON: {text[:200]}")
    end = max(text.rfind("]"), text.rfind("}"))
    data = json.loads(text[start : end + 1])
    if isinstance(data, dict):
        data = data.get("items", [])
    if not isinstance(data, list):
        raise ValueError(f"LLM returned unexpected JSON shape: {str(data)[:200]}")
    return data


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
        if "duplicate_of" in item:
            a.category = "__duplicate__"
            continue
        a.category = item.get("category", "") if item.get("category") in CATEGORIES else "行业"
        a.headline = (item.get("headline") or "").strip()
        a.llm_summary = (item.get("summary") or "").strip()
        a.tags = [str(t) for t in (item.get("tags") or [])][:3]
        if not a.headline:
            a.headline = a.title
        if not a.llm_summary:
            a.llm_summary = a.summary[:120]
    before = len(articles)
    articles = [a for a in articles if a.category != "__duplicate__"]
    if before != len(articles):
        print(f"[summarize] LLM merged {before - len(articles)} duplicates")
    print(f"[summarize] {sum(1 for a in articles if a.llm_summary)} summarized")
    return articles
