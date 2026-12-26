import html as html_lib
import os
import re
from datetime import datetime, timezone
from urllib.parse import quote_plus, urljoin


from .safe_fetch import safe_get, validate_public_url
from .util import http_session, strip_html


def _configured_source_hosts() -> tuple[str, ...] | None:
    """Optional production allowlist; unset keeps public-host validation only."""
    raw = os.environ.get("DENZA_SOURCE_ALLOWED_HOSTS", "")
    hosts = tuple(item.strip().lower() for item in raw.split(",") if item.strip())
    return hosts or None


def _validated_public_url(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        return ""
    try:
        return validate_public_url(value, allowed_hosts=_configured_source_hosts())
    except (TypeError, ValueError):
        return ""


def google_news_rss(query: str) -> str:
    return (
        f"https://news.google.com/rss/search?q={quote_plus(query)}"
        "&hl=en-IN&gl=IN&ceid=IN:en"
    )


def fetch_candidates(brain: dict, state: dict, limit: int = 20) -> list:
    """Fetch bounded, de-duplicated public RSS candidates."""
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 100:
        raise ValueError("limit must be an integer from 1 to 100")
    if not isinstance(brain, dict):
        raise ValueError("brain configuration must be an object")
    if not isinstance(state, dict):
        state = {}

    # Load the RSS parser only when research is invoked; this keeps CLI help
    # and unrelated modules importable in minimal environments.
    import feedparser

    configured_feeds = brain.get("rss_feeds")
    if not isinstance(configured_feeds, (list, tuple)):
        configured_feeds = []
    feeds = [url.strip() for url in configured_feeds
             if isinstance(url, str) and url.strip()][:5]
    query = brain.get("search_query") or brain.get("niche") or "technology"
    if not isinstance(query, str):
        query = "technology"
    feeds.insert(0, google_news_rss(query.strip()[:160] or "technology"))
    feeds = list(dict.fromkeys(feeds))
    seen_urls_raw = state.get("seen_urls", [])
    seen_titles_raw = state.get("seen_titles", [])
    seen_urls = {
        url for url in seen_urls_raw if isinstance(url, str)
    } if isinstance(seen_urls_raw, (list, tuple, set)) else set()
    seen_titles = [
        title.lower() for title in seen_titles_raw
        if isinstance(title, str)
    ] if isinstance(seen_titles_raw, (list, tuple, set)) else []
    sess = http_session()
    candidates = []
    for feed_url in feeds:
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
            raw_link = getattr(entry, "link", "")
            link = _validated_public_url(urljoin(feed_url, raw_link)) if isinstance(raw_link, str) else ""
            summary = strip_html(getattr(entry, "summary", ""))[:700]
            if not title or not link or link in seen_urls:
                continue
            tnorm = title.lower()
            if any(tnorm[:60] == st[:60] for st in seen_titles):
                continue
            image = ""
            for media in (getattr(entry, "media_thumbnail", None) or []):
                if isinstance(media, dict) and isinstance(media.get("url"), str):
                    image = _validated_public_url(urljoin(feed_url, media["url"]))
                    if image:
                        break
            source_name = ""
            if isinstance(getattr(entry, "source", None), dict):
                raw_source_name = entry.source.get("title", "")
                source_name = raw_source_name[:160] if isinstance(raw_source_name, str) else ""
            published = getattr(entry, "published", "")
            if not isinstance(published, str):
                published = ""
            candidates.append({
                "title": title[:500],
                "summary": summary,
                "url": link[:2048],
                "source_name": source_name or "News RSS",
                "published": published[:128],
                "image": image[:2048],
                "kind": "news",
            })
            seen_urls.add(link)
            seen_titles.append(tnorm)
            if len(candidates) >= limit:
                break
        if len(candidates) >= limit:
            break
    return candidates[:limit]


def evergreen_candidate(brain: dict, state: dict, index: int = 0) -> dict:
    if not isinstance(brain, dict):
        brain = {}
    if not isinstance(state, dict):
        state = {}
    if isinstance(index, bool) or not isinstance(index, int) or index < 0:
        raise ValueError("index must be a non-negative integer")
    niche = brain.get("niche") or "AI tools and technology"
    if not isinstance(niche, str):
        niche = "AI tools and technology"
    niche = niche.strip()[:120] or "AI tools and technology"
    seen_titles = state.get("seen_titles", [])
    seen_count = len(seen_titles) if isinstance(seen_titles, (list, tuple, set)) else 0
    angles = [
        f"One practical way to use {niche} to save time today",
        f"3 mistakes beginners make with {niche} and how to avoid them",
        f"A simple beginner workflow for {niche} explained step by step",
        f"What people misunderstand about {niche} — a practical breakdown",
        f"A quick checklist before you trust anything about {niche}",
        f"Free workflow idea for {niche} you can test on your phone",
    ]
    topic = angles[(index + seen_count) % len(angles)]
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
    if not isinstance(page_url, str) or not page_url.strip():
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
            image_url = urljoin(page_url, html_lib.unescape(m.group(1)))
            return _validated_public_url(image_url)[:2048]
    except Exception:
        pass
    return ""
