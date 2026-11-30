"""音乐资讯源配置加载。"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List

import yaml


@dataclass
class Feed:
    url: str
    name: str
    weight: float = 1.0
    category: str = "行业"


@dataclass
class Config:
    feeds: List[Feed]
    keywords: Dict[str, List[str]] = field(default_factory=dict)
    exclude_keywords: List[str] = field(default_factory=list)
    downgrade_keywords: List[str] = field(default_factory=list)
    top_n: int = 15
    days: int = 7
    output_dir: str = "output"
    max_per_category: int = 6

    @classmethod
    def load(cls, path: str | Path) -> "Config":
        with open(path, "r", encoding="utf-8") as f:
            data: Dict[str, Any] = yaml.safe_load(f)
        feeds = [Feed(**item) for item in data.get("feeds", [])]
        kw = data.get("keywords", {}) or {}
        keywords = {k: [w.lower() for w in v] for k, v in kw.items()}
        exclude = [str(w).lower() for w in (data.get("exclude_keywords", []) or [])]
        downgrade = [str(w).lower() for w in (data.get("downgrade_keywords", []) or [])]
        return cls(
            feeds=feeds,
            keywords=keywords,
            exclude_keywords=exclude,
            downgrade_keywords=downgrade,
            top_n=int(data.get("top_n", 15)),
            days=int(data.get("days", 7)),
            output_dir=str(data.get("output_dir", "output")),
            max_per_category=int(data.get("max_per_category", 6)),
        )
