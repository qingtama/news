"""数据模型。"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class Article:
    title: str
    url: str
    source: str
    source_weight: float = 1.0
    published: Optional[datetime] = None
    summary: str = ""
    image_url: Optional[str] = None
    # 初筛得分
    score: float = 0.0
    # LLM 输出
    category: str = ""
    headline: str = ""
    llm_summary: str = ""
    tags: list = field(default_factory=list)
    # 本地配图路径（相对于输出目录）
    local_image: Optional[str] = None
