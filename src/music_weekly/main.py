"""音乐周报入口。

用法：
    python -m music_weekly.main            # 完整流程（Key 从系统环境变量读取）
    python -m music_weekly.main --dry-run  # 只抓取+初筛，不调 LLM/生图

需要的环境变量：
    DEEPSEEK_API_KEY   DeepSeek API Key
    ZHIPU_API_KEY      智谱 API Key（不设则跳过封面生成）
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

from .config import Config
from .fetch import fetch_all
from .images import download_images, generate_cover
from .render import render, write_article
from .select import select
from .summarize import summarize


def main() -> int:
    parser = argparse.ArgumentParser(description="生成每周音乐资讯简报")
    parser.add_argument("--config", default="config.yaml", help="配置文件路径")
    parser.add_argument("--dry-run", action="store_true", help="只抓取和初筛，不调用 LLM / 生图")
    parser.add_argument("--cover-only", action="store_true", help="只重新生成封面图，不抓取/不调 LLM")
    args = parser.parse_args()

    cfg = Config.load(args.config)

    if args.cover_only:
        issue_id = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        issue_dir = Path(cfg.output_dir) / issue_id
        images_dir = issue_dir / "images"
        images_dir.mkdir(parents=True, exist_ok=True)
        cover = generate_cover(images_dir / f"cover-{issue_id}.jpg")
        if not cover:
            print("[main] cover generation failed")
            return 1
        # 同步更新 index.md 里的封面引用
        md_path = issue_dir / "index.md"
        if md_path.exists():
            md = re.sub(r"!\[本周封面\]\([^)]*\)", f"![本周封面]({cover})", md_path.read_text(encoding="utf-8"))
            md_path.write_text(md, encoding="utf-8")
        print(f"[main] cover: {cover}")
        return 0
    print(f"[main] fetching {len(cfg.feeds)} feeds ...")
    articles = fetch_all(cfg.feeds)
    if not articles:
        print("[main] no articles fetched, abort")
        return 1

    articles = select(articles, cfg)
    if not articles:
        print("[main] no articles in time window, abort")
        return 1

    if args.dry_run:
        for a in articles:
            print(f"  [{a.score:5.1f}] ({a.source}) {a.title}")
        return 0

    articles = summarize(articles)

    now = datetime.now(timezone.utc)
    issue_id = now.strftime("%Y-%m-%d")
    output_root = Path(cfg.output_dir)
    issue_dir = output_root / issue_id
    images_dir = issue_dir / "images"

    # 重跑同一期时清掉旧配图，避免上一次的残留文件和过期的图片引用
    if images_dir.exists():
        shutil.rmtree(images_dir)
    images_dir.mkdir(parents=True, exist_ok=True)

    download_images(articles, images_dir)
    cover = generate_cover(images_dir / f"cover-{issue_id}.jpg")

    md = render(articles, cover, issue_id)
    path = write_article(md, output_root, issue_id)
    print(f"[main] written: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
