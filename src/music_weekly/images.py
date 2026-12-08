"""配图：下载文章原图 + 生成封面。"""
from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path
from typing import List, Optional

import httpx

from .models import Article

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"


def _ext_from_url(url: str, content_type: str) -> str:
    m = re.search(r"\.(jpe?g|png|webp|gif)(?:\?|$)", url, flags=re.I)
    if m:
        ext = m.group(1).lower()
        return "jpg" if ext == "jpeg" else ext
    ct = content_type.split(";")[0].strip()
    return {
        "image/jpeg": "jpg",
        "image/png": "png",
        "image/webp": "webp",
        "image/gif": "gif",
    }.get(ct, "jpg")


def _og_image(client: httpx.Client, page_url: str) -> Optional[str]:
    """抓文章页的 og:image。Billboard/Rolling Stone 的 RSS 不含图片字段，
    但文章页有 Open Graph 协议。只请求一次，失败即放弃。"""
    try:
        r = client.get(page_url)
        r.raise_for_status()
        if not r.text:
            return None
        m = re.search(
            r'<meta[^>]+(?:property|name)=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
            r.text,
        ) or re.search(
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\']og:image["\']',
            r.text,
        )
        return m.group(1) if m else None
    except httpx.HTTPError:
        return None


def download_images(articles: List[Article], images_dir: Path) -> None:
    """把文章配图下载到本地，失败则跳过（文章不配图）。

    RSS 里的缩略图经常是站点通用图（logo、默认封面），多篇新闻会拿到同一张。
    这里按文件内容 hash 去重：同一张图只给第一条新闻用，其余视为无图。
    RSS 没图时抓文章页 og:image 兜底。
    """
    images_dir.mkdir(parents=True, exist_ok=True)
    seen_hashes: set = set()
    with httpx.Client(headers={"User-Agent": UA}, follow_redirects=True, timeout=30.0) as client:
        for i, a in enumerate(articles):
            if not a.image_url:
                a.image_url = _og_image(client, a.url)
                if not a.image_url:
                    continue
            try:
                r = client.get(a.image_url)
                r.raise_for_status()
                ct = r.headers.get("content-type", "")
                if not ct.startswith("image/"):
                    print(f"[images] skip {a.image_url}: not image ({ct})")
                    continue
                digest = hashlib.sha1(r.content).hexdigest()
                if digest in seen_hashes:
                    print(f"[images] skip duplicate image for: {a.title[:50]}")
                    continue
                seen_hashes.add(digest)
                ext = _ext_from_url(a.image_url, ct)
                fname = f"item-{i:02d}.{ext}"
                (images_dir / fname).write_bytes(r.content)
                a.local_image = f"images/{fname}"
            except httpx.HTTPError as e:
                print(f"[images] download failed {a.image_url}: {e}")


def generate_cover(
    out_path: Path,
    api_key: Optional[str] = None,
) -> Optional[str]:
    """用智谱 CogView 生成本周封面，返回本地相对路径（相对于 out_path 的父目录）。"""
    api_key = api_key or os.environ.get("ZHIPU_API_KEY")
    if not api_key:
        print("[images] ZHIPU_API_KEY not set, skip cover generation")
        return None
    try:
        from zhipuai import ZhipuAI
    except ImportError:
        print("[images] zhipuai not installed, skip cover generation")
        return None

    client = ZhipuAI(api_key=api_key)
    # 纯图形化、无人物、无文字：避免 AI 生图在人脸和文字上翻车
    prompt = (
        "扁平风格矢量插画，音乐主题横幅。画面元素：黑胶唱片、音符、声波、"
        "耳机、钢琴键、几何色块。大胆的撞色配色（深蓝、橙、粉、米白），"
        "现代平面设计感，构图简洁，大量留白，中央区域留空。"
        "不要人物，不要人脸，不要任何文字、字母、数字、logo、水印。"
    )
    try:
        resp = client.images.generations(
            model="cogview-3-flash",
            prompt=prompt,
            size="1440x720",
        )
        url = resp.data[0].url
        with httpx.Client(timeout=60.0) as client_http:
            r = client_http.get(url)
            r.raise_for_status()
        out_path.write_bytes(r.content)
        return f"images/{out_path.name}"
    except Exception as e:  # noqa: BLE001 - 封面失败不应中断整个流程
        print(f"[images] cover generation failed: {e}")
        return None
