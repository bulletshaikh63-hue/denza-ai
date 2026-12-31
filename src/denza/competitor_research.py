"""Official YouTube Data API competitor baselines; no page scraping."""
from __future__ import annotations
import re
import statistics
from typing import Iterable
from .util import http_session

_CHANNEL_ID = re.compile(r"^UC[A-Za-z0-9_-]{22}$")

class CompetitorResearchError(ValueError):
    """Raised when competitor research input is invalid."""

def normalize_channel_ids(values: str | Iterable[str]) -> list[str]:
    raw = values.split(",") if isinstance(values, str) else list(values)
    result = []
    for value in raw:
        channel_id = str(value or "").strip()
        if not channel_id:
            continue
        if not _CHANNEL_ID.fullmatch(channel_id):
            raise CompetitorResearchError("Use public YouTube channel IDs (UC + 22 characters), comma-separated.")
        if channel_id not in result:
            result.append(channel_id)
    if len(result) > 10:
        raise CompetitorResearchError("A maximum of 10 competitor channels can be analyzed per run.")
    return result

def fetch_youtube_competitor_baselines(channel_ids: str | Iterable[str], api_key: str,
                                       max_results: int = 25, session=None) -> list[dict]:
    """Return public recent-video median baselines from official YouTube Data API v3."""
    ids = normalize_channel_ids(channel_ids)
    if not ids:
        return []
    key = str(api_key or "").strip()
    if not key:
        raise CompetitorResearchError("Set the YOUTUBE_API_KEY GitHub Actions secret to enable competitor baselines.")
    if isinstance(max_results, bool) or not 3 <= max_results <= 50:
        raise CompetitorResearchError("max_results must be between 3 and 50.")
    client = session or http_session()
    output = []
    for channel_id in ids:
        search = client.get("https://www.googleapis.com/youtube/v3/search", params={
            "part": "id", "channelId": channel_id, "type": "video",
            "order": "date", "maxResults": max_results, "key": key,
        }, timeout=25)
        search.raise_for_status()
        video_ids = [item.get("id", {}).get("videoId", "") for item in search.json().get("items", [])]
        video_ids = [value for value in video_ids if re.fullmatch(r"[A-Za-z0-9_-]{11}", value)]
        if not video_ids:
            output.append({"channel_id": channel_id, "sample_count": 0, "baseline_ready": False,
                           "reason": "No public recent videos returned by YouTube Data API."})
            continue
        response = client.get("https://www.googleapis.com/youtube/v3/videos", params={
            "part": "snippet,statistics", "id": ",".join(video_ids), "key": key,
        }, timeout=25)
        response.raise_for_status()
        videos = []
        for item in response.json().get("items", []):
            stats, snippet = item.get("statistics") or {}, item.get("snippet") or {}
            try:
                views, likes, comments = (int(stats.get(name, 0)) for name in ("viewCount", "likeCount", "commentCount"))
            except (TypeError, ValueError):
                continue
            video_id = str(item.get("id", ""))
            videos.append({"video_id": video_id, "title": str(snippet.get("title", ""))[:300],
                           "published_at": snippet.get("publishedAt", ""), "views": views,
                           "likes": likes, "comments": comments,
                           "url": "https://www.youtube.com/watch?v=" + video_id})
        values = lambda name: [video[name] for video in videos]
        output.append({"channel_id": channel_id, "sample_count": len(videos),
                       "median_views": statistics.median(values("views")) if videos else None,
                       "median_likes": statistics.median(values("likes")) if videos else None,
                       "median_comments": statistics.median(values("comments")) if videos else None,
                       "baseline_ready": len(videos) >= 3,
                       "source": "YouTube Data API v3 public video statistics", "videos": videos})
    return output
