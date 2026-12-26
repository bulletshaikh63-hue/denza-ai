import html as html_lib
import os
import re
from datetime import datetime, timezone
from urllib.parse import quote_plus


from .safe_fetch import safe_get
from .util import http_session, strip_html


def _configured_source_hosts() -> tuple[str, ...] | None:
    """Optional production allowlist; unset keeps public-host validation only."""
    raw = os.environ.get("DENZA_SOURCE_ALLOWED_HOSTS", "")
    hosts = tuple(item.strip().lower() for item in raw.split(",") if item.strip())
    return hosts or None


def google_news_rss(query: str) -> str:
    return (
        f"https://news.google.com/rss/search?q={quote_plus(query)}"
        "&hl=en-IN&gl=IN&ceid=IN:en"
    )


def fetch_candidates(brain: dict, state: dict, limit: int = 20) -> list:
    # Load the RSS parser only when research is invoked; this keeps CLI help
    # and unrelated modules importable in minimal environments.
    import feedparser

    feeds = list(brain.get("rss_feeds") or [])
    q = (brain.get("search_query") or brain.get("niche") or "technology").strip()
    feeds.insert(0, google_news_rss(q))
    seen_urls = set(state.get("seen_urls", []))
    seen_titles = [t.lower() for t in state.get("seen_titles", [])]
    sess = http_session()
    candidates = []
    for feed_url in feeds[:6]:
        try:
            r = safe_get(
                sess,
                feed_url,
                timeout=18,
                max_bytes=2_000_000,
                allowed_hosts=_configured_source_hosts(),
                allowed_content_types=(
                    "application/rss+xml",
                    "application/atom+xml",
                    "application/xml",
                    "text/xml",
                    "text/plain",
                ),
            )
            parsed = feedparser.parse(r.content)
        except Exception:
            continue
        for entry in parsed.entries[:20]:
            title = html_lib.unescape(strip_html(getattr(entry, "title", ""))).strip()
            link = getattr(entry, "link", "") or ""
            summary = strip_html(getattr(entry, "summary", ""))[:700]
            if not title or not link or link in seen_urls:
                continue
            tnorm = title.lower()
            if any(tnorm[:60] == st[:60] for st in seen_titles):
                continue
            image = ""
            for media in (getattr(entry, "media_thumbnail", None) or []):
                if isinstance(media, dict) and media.get("url"):
                    image = media["url"]
                    break
            source_name = ""
            if isinstance(getattr(entry, "source", None), dict):
                source_name = entry.source.get("title", "")
            candidates.append({
                "title": title,
                "summary": summary,
                "url": link,
                "source_name": source_name or "News RSS",
                "published": getattr(entry, "published", ""),
                "image": image,
                "kind": "news",
            })
            if len(candidates) >= limit:
                break
        if len(candidates) >= limit:
            break
    return candidates[:limit]


def evergreen_candidate(brain: dict, state: dict, index: int = 0) -> dict:
    niche = (brain.get("niche") or "AI tools and technology").strip()
    angles = [
        f"One practical way to use {niche} to save time today",
        f"3 mistakes beginners make with {niche} and how to avoid them",
        f"A simple beginner workflow for {niche} explained step by step",
        f"What people misunderstand about {niche} — a practical breakdown",
        f"A quick checklist before you trust anything about {niche}",
        f"Free workflow idea for {niche} you can test on your phone",
    ]
    topic = angles[(index + len(state.get("seen_titles", []))) % len(angles)]
    return {
        "title": topic,
        "summary": f"Evergreen educational topic in niche: {niche}. Focus on practical steps and honest caveats.",
        "url": "",
        "source_name": "Evergreen",
        "published": datetime.now(timezone.utc).isoformat(),
        "image": "",
        "kind": "evergreen",
    }


def fetch_og_image(page_url: str) -> str:
    if not page_url:
        return ""
    try:
        r = safe_get(
            http_session(),
            page_url,
            timeout=12,
            max_bytes=2_000_000,
            allowed_hosts=_configured_source_hosts(),
            allowed_content_types=("text/html", "application/xhtml+xml"),
        )
        if r.status_code != 200:
            return ""
        m = re.search(r"""<meta[^>]+property=["']og:image["'][^>]+content=["']([^"']+)["']""", r.text, re.I)
        if not m:
            m = re.search(r"""<meta[^>]+content=["']([^"']+)["'][^>]+property=["']og:image["']""", r.text, re.I)
        if m:
            return html_lib.unescape(m.group(1))
    except Exception:
        pass
    return ""
