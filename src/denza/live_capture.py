"""Bounded capture of authorized, publicly reachable HLS live streams."""
from __future__ import annotations

import ipaddress
import os
import re
import socket
import subprocess
import time
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests


MAX_CAPTURE_SECONDS = 15 * 60
MAX_PLAYLIST_BYTES = 2 * 1024 * 1024
MAX_PLAYLIST_REFERENCES = 5000


class LiveCaptureError(RuntimeError):
    """Raised when a live HLS capture cannot be safely started or completed."""


def _allowed_host(host: str, allowlist: set[str]) -> bool:
    normalized = {item.strip().lower() for item in allowlist if item.strip()}
    if not host or host not in normalized or host == "localhost" or host.endswith((".local", ".internal")):
        return False
    try:
        ipaddress.ip_address(host)
        return False
    except ValueError:
        return "." in host


def _resolve_public_host(host: str) -> bool:
    """Reject allow-listed names that currently resolve to private or reserved IPs."""
    try:
        records = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError:
        return False
    addresses = {item[4][0] for item in records if item and item[4]}
    if not addresses:
        return False
    try:
        return all(ipaddress.ip_address(address).is_global for address in addresses)
    except ValueError:
        return False


def validate_hls_playlist(url: str, allowed_hosts: set[str] | None = None) -> tuple[str, str]:
    parsed = urlparse((url or "").strip())
    hosts = allowed_hosts if allowed_hosts is not None else {
        value.strip().lower() for value in os.environ.get("DENZA_LIVE_ALLOWED_HOSTS", "").split(",") if value.strip()
    }
    try:
        host = (parsed.hostname or "").lower()
        port = parsed.port
    except ValueError as exc:
        raise LiveCaptureError("HLS URL contains an invalid hostname or port.") from exc
    if (parsed.scheme != "https" or not _allowed_host(host, hosts) or parsed.username or parsed.password
            or parsed.query or parsed.fragment):
        raise LiveCaptureError("Use a clean HTTPS HLS URL on a host explicitly listed in DENZA_LIVE_ALLOWED_HOSTS.")
    if not _resolve_public_host(host):
        raise LiveCaptureError("The allow-listed stream host must resolve only to public IP addresses.")
    if port not in (None, 443):
        raise LiveCaptureError("Custom stream ports are not supported.")
    try:
        with requests.get(
            url,
            timeout=(10, 20),
            allow_redirects=False,
            stream=True,
            headers={"Accept": "application/vnd.apple.mpegurl, application/x-mpegURL, */*"},
        ) as response:
            if response.status_code in (301, 302, 303, 307, 308):
                raise LiveCaptureError("HLS playlist redirects are not accepted; use the final authorized HTTPS playlist URL.")
            response.raise_for_status()
            content_length = response.headers.get("Content-Length")
            if content_length and int(content_length) > MAX_PLAYLIST_BYTES:
                raise LiveCaptureError("HLS playlist exceeds the size limit.")
            chunks = []
            total_bytes = 0
            for chunk in response.iter_content(chunk_size=64 * 1024):
                if not chunk:
                    continue
                total_bytes += len(chunk)
                if total_bytes > MAX_PLAYLIST_BYTES:
                    raise LiveCaptureError("HLS playlist exceeds the size limit.")
                chunks.append(chunk)
            encoding = getattr(response, "encoding", None)
            if not isinstance(encoding, str) or not encoding:
                encoding = "utf-8-sig"
            playlist = b"".join(chunks).decode(encoding, errors="replace")
    except LiveCaptureError:
        raise
    except (requests.RequestException, ValueError) as exc:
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
            if len(references) > MAX_PLAYLIST_REFERENCES:
                raise LiveCaptureError("HLS playlist contains too many segment or key references.")
        for match in re.findall(r'URI="([^"]+)"', line):
            references.append(match)
            if len(references) > MAX_PLAYLIST_REFERENCES:
                raise LiveCaptureError("HLS playlist contains too many segment or key references.")
    for reference in references:
        target = urlparse(urljoin(url, reference))
        try:
            target_host = (target.hostname or "").lower()
            target_port = target.port
        except ValueError as exc:
            raise LiveCaptureError("Playlist segment URL contains an invalid hostname or port.") from exc
        if (target.scheme != "https" or target_host != host or target_port not in (None, 443)
                or target.username or target.password):
            raise LiveCaptureError("Playlist segments and keys must remain on the same allow-listed HTTPS host and standard port.")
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

def capture_hls_segments(url: str, destination_dir: str | Path, duration_seconds: int = 300,
                         segment_seconds: int = 60,
                         allowed_hosts: set[str] | None = None) -> list[Path]:
    """Capture an HLS stream into short MP4 chunks for rolling review processing."""
    if isinstance(duration_seconds, bool) or not isinstance(duration_seconds, int) or not 30 <= duration_seconds <= MAX_CAPTURE_SECONDS:
        raise LiveCaptureError(f"Capture duration must be between 30 and {MAX_CAPTURE_SECONDS} seconds.")
    if isinstance(segment_seconds, bool) or not isinstance(segment_seconds, int) or not 30 <= segment_seconds <= 180:
        raise LiveCaptureError("Segment duration must be between 30 and 180 seconds.")
    stream_url, _ = validate_hls_playlist(url, allowed_hosts=allowed_hosts)
    target = Path(destination_dir)
    target.mkdir(parents=True, exist_ok=True)
    pattern = target / "live_segment_%03d.mp4"
    command = [
        "ffmpeg", "-hide_banner", "-nostdin", "-y", "-loglevel", "error",
        "-rw_timeout", "15000000", "-protocol_whitelist", "https,tls,tcp,crypto",
        "-i", stream_url, "-t", str(duration_seconds), "-map", "0:v:0", "-map", "0:a?",
        "-c", "copy", "-f", "segment", "-segment_time", str(segment_seconds),
        "-reset_timestamps", "1", "-segment_format", "mp4",
        "-segment_format_options", "movflags=+faststart", str(pattern),
    ]
    # Remove stale output from an earlier attempt before bounded retries.
    for stale in target.glob("live_segment_*.mp4"):
        stale.unlink(missing_ok=True)
    result = None
    last_error = ""
    for attempt in range(3):
        try:
            result = subprocess.run(command, capture_output=True, text=True,
                                    timeout=duration_seconds + 120, check=False)
            if result.returncode != 0:
                last_error = (result.stderr or "FFmpeg exited unsuccessfully.")[-1200:]
        except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
            last_error = str(exc)
        # A transient failure is retried only when no usable segment exists.
        if any(item.is_file() and item.stat().st_size > 0 for item in target.glob("live_segment_*.mp4")):
            break
        if attempt < 2:
            time.sleep(2 ** attempt)
    if result is None and not last_error:
        last_error = "FFmpeg did not start."
    files = sorted(target.glob("live_segment_*.mp4"))
    files = [item for item in files if item.is_file() and item.stat().st_size > 0]
    if not files:
        detail = last_error or ((result.stderr if result else "") or "No usable segments were produced.")[-1200:]
        raise LiveCaptureError(f"FFmpeg could not create live segments after bounded retries: {detail}")
    # A stream may end or disconnect after producing valid chunks; preserve those chunks.
    return files



def capture_hls_segments_incremental(url: str, destination_dir: str | Path,
                                     duration_seconds: int = 300, segment_seconds: int = 60,
                                     allowed_hosts: set[str] | None = None,
                                     on_segment=None, poll_seconds: float = 1.0) -> list[Path]:
    """Capture with FFmpeg while processing each closed segment before capture ends."""
    if isinstance(duration_seconds, bool) or not isinstance(duration_seconds, int) or not 30 <= duration_seconds <= MAX_CAPTURE_SECONDS:
        raise LiveCaptureError(f"Capture duration must be between 30 and {MAX_CAPTURE_SECONDS} seconds.")
    if isinstance(segment_seconds, bool) or not isinstance(segment_seconds, int) or not 30 <= segment_seconds <= 180:
        raise LiveCaptureError("Segment duration must be between 30 and 180 seconds.")
    stream_url, _ = validate_hls_playlist(url, allowed_hosts=allowed_hosts)
    target = Path(destination_dir)
    target.mkdir(parents=True, exist_ok=True)
    for stale in target.glob("live_segment_*.mp4"):
        stale.unlink(missing_ok=True)
    pattern = target / "live_segment_%03d.mp4"
    command = [
        "ffmpeg", "-hide_banner", "-nostdin", "-y", "-loglevel", "error",
        "-rw_timeout", "15000000", "-protocol_whitelist", "https,tls,tcp,crypto",
        "-i", stream_url, "-t", str(duration_seconds), "-map", "0:v:0", "-map", "0:a?",
        "-c", "copy", "-f", "segment", "-segment_time", str(segment_seconds),
        "-reset_timestamps", "1", "-segment_format", "mp4",
        "-segment_format_options", "movflags=+faststart", str(pattern),
    ]
    processed: set[Path] = set()
    last_error = ""
    for attempt in range(3):
        try:
            process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, text=True)
            deadline = time.monotonic() + duration_seconds + 120
            while process.poll() is None:
                if time.monotonic() > deadline:
                    process.terminate()
                    try:
                        process.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        process.kill()
                    last_error = "FFmpeg live capture exceeded its bounded runtime."
                    break
                files = sorted(target.glob("live_segment_*.mp4"))
                # The newest file may still be written by FFmpeg; only process earlier closed files.
                ready = [item for item in files[:-1] if item not in processed and item.is_file() and item.stat().st_size > 0]
                for item in ready:
                    if on_segment:
                        try:
                            on_segment(item)
                        except Exception:
                            process.terminate()
                            try:
                                process.wait(timeout=10)
                            except subprocess.TimeoutExpired:
                                process.kill()
                            raise
                    processed.add(item)
                time.sleep(max(0.1, min(float(poll_seconds), 5.0)))
            if process.returncode != 0:
                last_error = "FFmpeg exited unsuccessfully."
            files = sorted(target.glob("live_segment_*.mp4"))
            for item in files:
                if item not in processed and item.is_file() and item.stat().st_size > 0:
                    if on_segment:
                        on_segment(item)
                    processed.add(item)
            valid_files = [item for item in files if item.is_file() and item.stat().st_size > 0]
            if valid_files:
                break
            if attempt < 2:
                time.sleep(2 ** attempt)
        except FileNotFoundError as exc:
            last_error = str(exc)
            break
        except subprocess.TimeoutExpired as exc:
            last_error = str(exc)
            break
    files = sorted(item for item in target.glob("live_segment_*.mp4") if item.is_file() and item.stat().st_size > 0)
    if not files:
        raise LiveCaptureError(f"FFmpeg could not create live segments after bounded retries: {last_error or 'No usable segments.'}")
    return files
