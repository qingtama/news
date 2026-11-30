"""测试：筛选、去重、打分、渲染逻辑（不调用真实 API）。"""
from datetime import datetime, timedelta, timezone

from music_weekly.config import Config
from music_weekly.models import Article
from music_weekly.select import dedupe, is_similar, score_article, select
from music_weekly.render import render
from music_weekly.summarize import _extract_json


class TestExtractJson:
    def test_object_with_items(self):
        assert _extract_json('{"items": [{"id": 0}]}') == [{"id": 0}]

    def test_bare_array_in_fence(self):
        assert _extract_json('```json\n[{"id": 1}]\n```') == [{"id": 1}]

    def test_plain_array(self):
        assert _extract_json('[{"id": 2}]') == [{"id": 2}]

    def test_invalid_raises(self):
        import pytest
        with pytest.raises(ValueError):
            _extract_json("no json here")


def _cfg() -> Config:
    return Config(
        feeds=[],
        keywords={
            "新专辑": ["album", "single"],
            "巡演": ["tour"],
            "榜单": ["hot 100"],
        },
        exclude_keywords=["coupon"],
        downgrade_keywords=["nfl", "thanksgiving"],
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
    def test_same_title(self):
        assert is_similar(_art("Taylor Swift announces new album"), _art("Taylor Swift announces new album"))

    def test_same_event_different_headlines(self):
        a = _art("Olivia Rodrigo Drops Official Version of 'Miss This Christmas' on Amazon Music",
                 summary="Olivia Rodrigo has released Miss This Christmas.")
        b = _art("Olivia Rodrigo Shares Second Holiday Song 'Miss This Christmas'",
                 summary="Olivia Rodrigo unveiled Miss This Christmas via Amazon Music.")
        assert is_similar(a, b)

    def test_different_events(self):
        assert not is_similar(
            _art("Taylor Swift announces new album"),
            _art("Drake drops surprise mixtape"),
        )

    def test_different_events_same_artist(self):
        # 同一艺人的两件不同事不应合并
        a = _art("Snoop Dogg Teams Up With Feid for Thanksgiving Single",
                 summary="Snoop Dogg and Feid recorded a song in Los Angeles.")
        b = _art("Snoop Dogg Launches Cereal Brand",
                 summary="Snoop Dogg announced a breakfast cereal called Snoop Loopz.")
        assert not is_similar(a, b)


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

    def test_downgrade_beats_keyword(self):
        # 同样命中 tour，但带 NFL 的应该排后面
        cfg = _cfg()
        a = _art("Band announces tour dates")
        b = _art("Band performs at NFL halftime tour kickoff")
        assert score_article(a, cfg) > score_article(b, cfg)

    def test_title_keyword_weighs_more_than_summary(self):
        cfg = _cfg()
        a = _art("New album", summary="")
        b = _art("Something", summary="about an album")
        assert score_article(a, cfg) > score_article(b, cfg)


class TestExclude:
    def test_exclude_only_matches_title(self):
        cfg = _cfg()
        arts = [
            _art("Artist releases new album", summary="Use this coupon for a discount"),
            _art("Best coupon deals this week"),
        ]
        kept = select(arts, cfg, now=datetime.now(timezone.utc))
        assert [a.title for a in kept] == ["Artist releases new album"]


class TestRender:
    def test_render_basic(self):
        a = _art("Album X", headline="专辑 X 发行", llm_summary="摘要", category="新专辑", tags=["X"])
        md = render([a], None, issue_id="2026-01-05")
        assert "2026-01-05" in md
        assert "专辑 X 发行" in md
        assert "## 🎵 新专辑" in md
