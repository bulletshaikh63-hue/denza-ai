"""Safe downloader for user-owned GitHub Release video assets."""
from pathlib import Path
from urllib.parse import urlparse
import requests

MAX_VIDEO_BYTES = 500 * 1024 * 1024
ALLOWED_HOSTS = {"github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"}
ALLOWED_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm"}


class VideoDownloadError(RuntimeError):
    pass


def _trusted_asset_url(value: str) -> bool:
    parsed = urlparse(value)
    try:
        port = parsed.port
    except ValueError:
        return False
    return parsed.scheme == "https" and parsed.hostname in ALLOWED_HOSTS and not parsed.username and not parsed.password and port in (None, 443)


def download_release_video(url: str, destination: str | Path, max_bytes: int = MAX_VIDEO_BYTES) -> Path:
    parsed = urlparse((url or "").strip())
    try:
        port = parsed.port
    except ValueError as exc:
        raise VideoDownloadError("Invalid GitHub Release URL port.") from exc
    if (parsed.scheme != "https" or parsed.hostname != "github.com" or port not in (None, 443)
            or parsed.username or parsed.password or "/releases/download/" not in parsed.path):
        raise VideoDownloadError("Only HTTPS GitHub Release asset URLs are accepted.")
    if Path(parsed.path).suffix.lower() not in ALLOWED_SUFFIXES:
        raise VideoDownloadError("Use an MP4, MOV, MKV or WebM release asset.")
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with requests.get(url, stream=True, timeout=(15, 90), allow_redirects=False) as first:
            if first.status_code in {301, 302, 303, 307, 308}:
                from urllib.parse import urljoin
                final_url = urljoin(url, first.headers.get("Location", ""))
                if not _trusted_asset_url(final_url):
                    raise VideoDownloadError("GitHub Release redirected to an untrusted host.")
            else:
                if not _trusted_asset_url(first.url):
                    raise VideoDownloadError("Release asset response used an untrusted host.")
                first.raise_for_status()
                return _stream_response(first, target, max_bytes)
        with requests.get(final_url, stream=True, timeout=(15, 90), allow_redirects=False) as response:
            if not _trusted_asset_url(response.url) or response.status_code in {301, 302, 303, 307, 308}:
                raise VideoDownloadError("Release asset used an unsupported redirect.")
            response.raise_for_status()
            return _stream_response(response, target, max_bytes)
    except VideoDownloadError:
        target.unlink(missing_ok=True)
        raise
    except requests.RequestException as exc:
        target.unlink(missing_ok=True)
        raise VideoDownloadError(f"Video download failed: {exc}") from exc


def _stream_response(response, target: Path, max_bytes: int) -> Path:
    total = 0
    length = response.headers.get("Content-Length")
    if length and int(length) > max_bytes:
        raise VideoDownloadError("Video exceeds the 500 MB limit.")
    with target.open("wb") as output:
        for chunk in response.iter_content(chunk_size=1024 * 1024):
            if not chunk:
                continue
            total += len(chunk)
            if total > max_bytes:
                raise VideoDownloadError("Video exceeds the 500 MB limit.")
            output.write(chunk)
    if not total:
        target.unlink(missing_ok=True)
        raise VideoDownloadError("Downloaded video is empty.")
    return target
