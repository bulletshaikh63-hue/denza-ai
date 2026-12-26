"""Safe validation for user-submitted public reference-video URLs.

This module validates URL shape only. It does not fetch, scrape, download, or
bypass platform access controls. Any future fetcher must independently enforce
DNS/IP checks after resolution and use an approved platform API.
"""
from __future__ import annotations

import ipaddress
import re
from urllib.parse import parse_qs, urlsplit, urlunsplit


_ALLOWED_HOSTS = {
    "instagram.com",
    "www.instagram.com",
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "youtu.be",
}
_YOUTUBE_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com"}
_ALLOWED_PATHS = {
    "instagram.com": re.compile(r"^/(?:reel|reels|p)/[A-Za-z0-9_-]+/?$"),
    "www.instagram.com": re.compile(r"^/(?:reel|reels|p)/[A-Za-z0-9_-]+/?$"),
    "youtube.com": re.compile(r"^/(?:shorts/[A-Za-z0-9_-]+|watch)/?$"),
    "www.youtube.com": re.compile(r"^/(?:shorts/[A-Za-z0-9_-]+|watch)/?$"),
    "m.youtube.com": re.compile(r"^/(?:shorts/[A-Za-z0-9_-]+|watch)/?$"),
    "youtu.be": re.compile(r"^/[A-Za-z0-9_-]{6,}/?$"),
}
_VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{6,20}$")


def validate_reference_video_url(value: str) -> str:
    """Return a normalized allowed public-video URL or raise ValueError."""
    if not isinstance(value, str) or not value.strip() or len(value) > 2048:
        raise ValueError("A valid reference video URL is required")
    raw = value.strip()
    # urlsplit silently strips some ASCII tabs/newlines. Reject control bytes
    # before parsing so validation never canonicalizes a different input.
    if any(ord(char) < 32 or ord(char) == 127 for char in raw):
        raise ValueError("Control characters are not allowed in reference URLs")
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
    if not path_pattern.fullmatch(parsed.path):
        raise ValueError("URL does not identify a supported public video path")

    query = ""
    if host in _YOUTUBE_HOSTS and parsed.path.rstrip("/") == "/watch":
        try:
            params = parse_qs(parsed.query, keep_blank_values=True, strict_parsing=True)
        except ValueError as exc:
            raise ValueError("Malformed YouTube watch query") from exc
        video_ids = params.get("v", [])
        if len(video_ids) != 1 or not _VIDEO_ID.fullmatch(video_ids[0]):
            raise ValueError("YouTube watch URL must contain exactly one valid video ID")
        query = f"v={video_ids[0]}"

    return urlunsplit(("https", host, parsed.path, query, ""))
