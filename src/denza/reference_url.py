"""Safe validation for user-submitted public reference-video URLs.

This module validates URL shape only. It does not fetch, scrape, download, or
bypass platform access controls. Any future fetcher must independently enforce
DNS/IP checks after resolution and use an approved platform API.
"""
from __future__ import annotations

import ipaddress
import re
from urllib.parse import urlsplit


_ALLOWED_HOSTS = {
    "instagram.com",
    "www.instagram.com",
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "youtu.be",
}
_ALLOWED_PATHS = {
    "instagram.com": re.compile(r"^/(?:reel|reels|p)/[A-Za-z0-9_-]+/?$"),
    "www.instagram.com": re.compile(r"^/(?:reel|reels|p)/[A-Za-z0-9_-]+/?$"),
    "youtube.com": re.compile(r"^/(?:shorts/[A-Za-z0-9_-]+|watch)/?$"),
    "www.youtube.com": re.compile(r"^/(?:shorts/[A-Za-z0-9_-]+|watch)/?$"),
    "m.youtube.com": re.compile(r"^/(?:shorts/[A-Za-z0-9_-]+|watch)/?$"),
    "youtu.be": re.compile(r"^/[A-Za-z0-9_-]{6,}/?$"),
}


def validate_reference_video_url(value: str) -> str:
    """Return a normalized allowed public-video URL or raise ValueError."""
    if not isinstance(value, str) or not value.strip() or len(value) > 2048:
        raise ValueError("A valid reference video URL is required")
    raw = value.strip()
    try:
        parsed = urlsplit(raw)
        host = (parsed.hostname or "").rstrip(".").lower()
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Malformed reference video URL") from exc

    if parsed.scheme.lower() != "https":
        raise ValueError("Only HTTPS reference URLs are accepted")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Credentials are not allowed in reference URLs")
    if not host or host not in _ALLOWED_HOSTS:
        raise ValueError("Reference URL host is not an allowed public video platform")
    if port not in (None, 443):
        raise ValueError("Non-standard URL ports are not allowed")
    if parsed.fragment:
        raise ValueError("URL fragments are not accepted")

    # Explicitly reject IP literals, even if globally routable. Platform URLs
    # should use the documented hostnames rather than caller-selected addresses.
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        raise ValueError("IP-address reference URLs are not accepted")

    path_pattern = _ALLOWED_PATHS[host]
    if not path_pattern.fullmatch(parsed.path) and not (
        host in {"youtube.com", "www.youtube.com", "m.youtube.com"}
        and parsed.path == "/watch"
    ):
        raise ValueError("URL does not identify a supported public video path")

    # Keep only the canonical URL components needed to identify the public
    # reference. Query parameters are preserved for YouTube video IDs.
    return parsed.geturl()
