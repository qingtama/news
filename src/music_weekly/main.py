"""音乐周报入口。

用法：
    python -m music_weekly.main            # 完整流程（Key 从 .env 或环境变量读取）
    python -m music_weekly.main --dry-run  # 只抓取+初筛，不调 LLM/生图
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

from .config import Config
from .fetch import fetch_all
from .images import download_images, generate_cover
from .render import render, write_article
from .select import select
from .summarize import summarize


def main() -> int:
    # 从项目根目录的 .env 读取 API Key（已 gitignore）
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")

    parser = argparse.ArgumentParser(description="生成每周音乐资讯简报")
    parser.add_argument("--config", default="config.yaml", help="配置文件路径")
    parser.add_argument("--dry-run", action="store_true", help="只抓取和初筛，不调用 LLM / 生图")
    args = parser.parse_args()

    cfg = Config.load(args.config)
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
    images_dir = output_root / issue_id / "images"

    download_images(articles, images_dir)
    top_headline = articles[0].headline or articles[0].title
    cover = generate_cover(top_headline, images_dir / "cover.jpg")

    md = render(articles, cover, issue_id)
    path = write_article(md, output_root, issue_id)
    print(f"[main] written: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
