"""Account/page-scoped analytics storage for explicitly authorized metrics.

Live API observations and sample/demo metrics are kept in separate partitions.
This module does not fetch platform data or infer access to any connected account.
"""
from __future__ import annotations

import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class AnalyticsError(ValueError):
    pass


_PAGE_ID = re.compile(r"^[A-Za-z0-9_-]{1,100}$")
_POST_ID = re.compile(r"^[A-Za-z0-9._:-]{1,256}$")
_TOPIC = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
_PLATFORMS = {"instagram", "youtube"}
_SOURCES = {"live_api", "sample"}
_METRICS = ("views", "reach", "likes", "comments", "shares", "saves", "clicks")


def _page(value: Any) -> str:
    if not isinstance(value, str) or _PAGE_ID.fullmatch(value) is None:
        raise AnalyticsError("page_id is invalid")
    return value


def _source(value: Any) -> str:
    if not isinstance(value, str) or value not in _SOURCES:
        raise AnalyticsError("source must be live_api or sample")
    return value


def _timestamp(value: Any) -> str:
    if not isinstance(value, str):
        raise AnalyticsError("measured_at must be an ISO timestamp")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise AnalyticsError("measured_at is invalid") from exc
    if parsed.tzinfo is None:
        raise AnalyticsError("measured_at must include a timezone")
    return parsed.astimezone(timezone.utc).isoformat()


class AnalyticsStore:
    """Single-host SQLite store partitioned by page, platform and data source."""

    def __init__(self, database_path: str | Path):
        self.path = Path(database_path).expanduser().resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            self.path.parent.chmod(0o700)
        except OSError:
            pass
        with self._connection() as db:
            db.execute(
                """CREATE TABLE IF NOT EXISTS post_metrics (
                    page_id TEXT NOT NULL,
                    platform TEXT NOT NULL,
                    post_id TEXT NOT NULL,
                    measured_at TEXT NOT NULL,
                    source TEXT NOT NULL CHECK(source IN ('live_api', 'sample')),
                    topic_tag TEXT NOT NULL DEFAULT '',
                    views INTEGER NOT NULL CHECK(views >= 0),
                    reach INTEGER NOT NULL CHECK(reach >= 0),
                    likes INTEGER NOT NULL CHECK(likes >= 0),
                    comments INTEGER NOT NULL CHECK(comments >= 0),
                    shares INTEGER NOT NULL CHECK(shares >= 0),
                    saves INTEGER NOT NULL CHECK(saves >= 0),
                    clicks INTEGER NOT NULL CHECK(clicks >= 0),
                    PRIMARY KEY(page_id, platform, post_id, measured_at, source)
                )"""
            )
            db.execute(
                "CREATE INDEX IF NOT EXISTS idx_post_metrics_page_source "
                "ON post_metrics(page_id, source, measured_at)"
            )
        try:
            self.path.chmod(0o600)
        except OSError:
            pass

    @contextmanager
    def _connection(self):
        db = sqlite3.connect(str(self.path), timeout=10)
        try:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA synchronous=FULL")
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    def record(
        self,
        *,
        page_id: str,
        platform: str,
        post_id: str,
        measured_at: str,
        source: str,
        metrics: dict[str, Any],
        topic_tag: str = "",
    ) -> None:
        page = _page(page_id)
        if not isinstance(platform, str) or platform not in _PLATFORMS:
            raise AnalyticsError("platform must be instagram or youtube")
        if not isinstance(post_id, str) or _POST_ID.fullmatch(post_id) is None:
            raise AnalyticsError("post_id is invalid")
        stamp = _timestamp(measured_at)
        data_source = _source(source)
        if not isinstance(metrics, dict):
            raise AnalyticsError("metrics must be an object")
        values = []
        for key in _METRICS:
            value = metrics.get(key, 0)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise AnalyticsError(f"{key} must be a non-negative integer")
            values.append(value)
        if not isinstance(topic_tag, str) or (topic_tag and _TOPIC.fullmatch(topic_tag) is None):
            raise AnalyticsError("topic_tag must be a lowercase slug")
        with self._connection() as db:
            db.execute(
                """INSERT INTO post_metrics
                   (page_id, platform, post_id, measured_at, source, topic_tag,
                    views, reach, likes, comments, shares, saves, clicks)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                   ON CONFLICT(page_id, platform, post_id, measured_at, source)
                   DO UPDATE SET topic_tag=excluded.topic_tag, views=excluded.views,
                    reach=excluded.reach, likes=excluded.likes, comments=excluded.comments,
                    shares=excluded.shares, saves=excluded.saves, clicks=excluded.clicks""",
                (page, platform, post_id, stamp, data_source, topic_tag, *values),
            )

    def summary(self, page_id: str, *, source: str = "live_api") -> dict[str, Any]:
        page = _page(page_id)
        data_source = _source(source)
        with self._connection() as db:
            row = db.execute(
                """SELECT COUNT(*), COALESCE(SUM(views), 0), COALESCE(SUM(reach), 0),
                          COALESCE(SUM(likes), 0), COALESCE(SUM(comments), 0),
                          COALESCE(SUM(shares), 0), COALESCE(SUM(saves), 0),
                          COALESCE(SUM(clicks), 0)
                   FROM post_metrics WHERE page_id=? AND source=?""",
                (page, data_source),
            ).fetchone()
        posts, views, reach, likes, comments, shares, saves, clicks = row
        interactions = likes + comments + shares + saves
        denominator = reach if reach > 0 else views
        return {
            "page_id": page,
            "source": data_source,
            "is_live_data": data_source == "live_api",
            "posts": posts,
            "views": views,
            "reach": reach,
            "likes": likes,
            "comments": comments,
            "shares": shares,
            "saves": saves,
            "clicks": clicks,
            "interactions": interactions,
            "engagement_rate_percent": round(interactions / denominator * 100, 2) if denominator else 0.0,
        }

    def top_topics(
        self,
        page_id: str,
        *,
        source: str = "live_api",
        minimum_posts: int = 3,
    ) -> list[dict[str, Any]]:
        page = _page(page_id)
        data_source = _source(source)
        if isinstance(minimum_posts, bool) or not isinstance(minimum_posts, int) or not 1 <= minimum_posts <= 100:
            raise AnalyticsError("minimum_posts must be an integer from 1 to 100")
        with self._connection() as db:
            rows = db.execute(
                """SELECT topic_tag, COUNT(*),
                          SUM(likes + comments + shares + saves),
                          SUM(CASE WHEN reach > 0 THEN reach ELSE views END)
                   FROM post_metrics
                   WHERE page_id=? AND source=? AND topic_tag <> ''
                   GROUP BY topic_tag HAVING COUNT(*) >= ?
                   ORDER BY (1.0 * SUM(likes + comments + shares + saves)) /
                            MAX(1, SUM(CASE WHEN reach > 0 THEN reach ELSE views END)) DESC,
                            topic_tag ASC""",
                (page, data_source, minimum_posts),
            ).fetchall()
        return [
            {
                "topic_tag": tag,
                "posts": count,
                "engagement_rate_percent": round(interactions / denominator * 100, 2) if denominator else 0.0,
                "source": data_source,
                "is_live_data": data_source == "live_api",
            }
            for tag, count, interactions, denominator in rows
        ]
