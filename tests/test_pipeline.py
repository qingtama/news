"""测试：筛选、去重、打分、渲染逻辑（不调用真实 API）。"""
from datetime import datetime, timedelta, timezone

from music_weekly.config import Config
from music_weekly.models import Article
from music_weekly.select import dedupe, is_similar, score_article, select
from music_weekly.render import render


def _cfg() -> Config:
    return Config(
        feeds=[],
        keywords={
            "新专辑": ["album", "single"],
            "巡演": ["tour"],
            "榜单": ["hot 100"],
        },
        top_n=3,
        days=7,
        max_per_category=3,
    )


def _art(title: str, days_ago: float = 0, **kw) -> Article:
    now = datetime.now(timezone.utc)
    defaults = dict(
        title=title,
        url=f"https://example.com/{title.replace(' ', '-')}",
        source="Test",
        published=now - timedelta(days=days_ago),
    )
    defaults.update(kw)
    return Article(**defaults)


class TestSimilar:
    def test_same_event_different_sources(self):
        assert is_similar("Taylor Swift announces new album", "Taylor Swift announces new album")

    def test_different_events(self):
        assert not is_similar("Taylor Swift announces new album", "Drake drops surprise mixtape")


class TestDedupe:
    def test_keeps_higher_weight(self):
        a = _art("Taylor Swift announces new album", source_weight=1.0)
        b = _art("Taylor Swift announces new album", source_weight=1.3)
        kept = dedupe([a, b])
        assert len(kept) == 1 and kept[0].source_weight == 1.3


class TestSelect:
    def test_filters_old(self):
        now = datetime.now(timezone.utc)
        arts = [_art("fresh", 0), _art("old", 30)]
        kept = select(arts, _cfg(), now=now)
        assert len(kept) == 1 and kept[0].title == "fresh"

    def test_scores_keywords(self):
        cfg = _cfg()
        a = _art("New album out now", summary="the album drops")
        b = _art("Some random thing", summary="")
        assert score_article(a, cfg) > score_article(b, cfg)


class TestRender:
    def test_render_basic(self):
        a = _art("Album X", headline="专辑 X 发行", llm_summary="摘要", category="新专辑", tags=["X"])
        md = render([a], None, issue_id="2026-01-05")
        assert "2026-01-05" in md
        assert "专辑 X 发行" in md
        assert "## 🎵 新专辑" in md
