"""Bounded capture of authorized, publicly reachable HLS live streams."""
from __future__ import annotations

import ipaddress
import os
import re
import subprocess
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests


MAX_CAPTURE_SECONDS = 15 * 60
MAX_PLAYLIST_BYTES = 2 * 1024 * 1024


class LiveCaptureError(RuntimeError):
    """Raised when a live HLS capture cannot be safely started or completed."""


def _allowed_host(host: str, allowlist: set[str]) -> bool:
    if not host or host not in allowlist or host == "localhost" or host.endswith((".local", ".internal")):
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        return "." in host


def validate_hls_playlist(url: str, allowed_hosts: set[str] | None = None) -> tuple[str, str]:
    parsed = urlparse((url or "").strip())
    hosts = allowed_hosts if allowed_hosts is not None else {
        value.strip().lower() for value in os.environ.get("DENZA_LIVE_ALLOWED_HOSTS", "").split(",") if value.strip()
    }
    host = (parsed.hostname or "").lower()
    if parsed.scheme != "https" or not _allowed_host(host, hosts) or parsed.username or parsed.password:
        raise LiveCaptureError("Use an HTTPS HLS URL on a host explicitly listed in DENZA_LIVE_ALLOWED_HOSTS.")
    if parsed.port not in (None, 443):
        raise LiveCaptureError("Custom stream ports are not supported.")
    try:
        response = requests.get(url, timeout=(10, 20), allow_redirects=False,
                                headers={"Accept": "application/vnd.apple.mpegurl, application/x-mpegURL, */*"})
        if response.status_code in (301, 302, 303, 307, 308):
            raise LiveCaptureError("HLS playlist redirects are not accepted; use the final authorized HTTPS playlist URL.")
        response.raise_for_status()
        if len(response.content) > MAX_PLAYLIST_BYTES:
            raise LiveCaptureError("HLS playlist exceeds the size limit.")
        playlist = response.text
    except requests.RequestException as exc:
        raise LiveCaptureError(f"Could not read HLS playlist: {exc}") from exc
    if not playlist.lstrip().startswith("#EXTM3U"):
        raise LiveCaptureError("The URL did not return an HLS playlist.")
    if "#EXT-X-STREAM-INF" in playlist:
        raise LiveCaptureError("Master playlists are not supported; use a media-playlist URL.")
    references = []
    for line in playlist.splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            references.append(line)
        for match in re.findall(r'URI="([^"]+)"', line):
            references.append(match)
    for reference in references:
        target = urlparse(urljoin(url, reference))
        if target.scheme != "https" or (target.hostname or "").lower() != host or target.username or target.password:
            raise LiveCaptureError("Playlist segments and keys must remain on the same allow-listed HTTPS host.")
    return url, host


def capture_hls_stream(url: str, destination: str | Path, duration_seconds: int = 300,
                       allowed_hosts: set[str] | None = None) -> Path:
    if isinstance(duration_seconds, bool) or not isinstance(duration_seconds, int) or not 30 <= duration_seconds <= MAX_CAPTURE_SECONDS:
        raise LiveCaptureError(f"Capture duration must be between 30 and {MAX_CAPTURE_SECONDS} seconds.")
    stream_url, _ = validate_hls_playlist(url, allowed_hosts=allowed_hosts)
    target = Path(destination)
    if target.suffix.lower() != ".mp4":
        raise LiveCaptureError("Live capture output must use the .mp4 extension.")
    target.parent.mkdir(parents=True, exist_ok=True)
    command = [
        "ffmpeg", "-hide_banner", "-nostdin", "-y", "-loglevel", "error",
        "-rw_timeout", "15000000", "-protocol_whitelist", "https,tls,tcp,crypto",
        "-i", stream_url, "-t", str(duration_seconds), "-map", "0:v:0", "-map", "0:a?",
        "-c", "copy", "-bsf:a", "aac_adtstoasc", "-movflags", "+faststart", str(target),
    ]
    try:
        result = subprocess.run(command, capture_output=True, text=True,
                                timeout=duration_seconds + 120, check=False)
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        target.unlink(missing_ok=True)
        raise LiveCaptureError(f"FFmpeg live capture failed or timed out: {exc}") from exc
    if result.returncode != 0 or not target.exists() or target.stat().st_size == 0:
        target.unlink(missing_ok=True)
        detail = (result.stderr or "No output was produced.")[-1200:]
        raise LiveCaptureError(f"FFmpeg could not capture this HLS stream: {detail}")
    return target
