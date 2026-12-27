"""Safe downloader for user-owned GitHub Release video assets."""
from pathlib import Path
from urllib.parse import urlparse
import requests

MAX_VIDEO_BYTES = 500 * 1024 * 1024
ALLOWED_HOSTS = {"github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"}
ALLOWED_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm"}


class VideoDownloadError(RuntimeError):
    pass


def download_release_video(url: str, destination: str | Path, max_bytes: int = MAX_VIDEO_BYTES) -> Path:
    parsed = urlparse(url.strip())
    if parsed.scheme != "https" or parsed.hostname != "github.com" or "/releases/download/" not in parsed.path:
        raise VideoDownloadError("Only HTTPS GitHub Release asset URLs are accepted.")
    if Path(parsed.path).suffix.lower() not in ALLOWED_SUFFIXES:
        raise VideoDownloadError("Use an MP4, MOV, MKV or WebM release asset.")
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    try:
        with requests.get(url, stream=True, timeout=(15, 90), allow_redirects=True) as response:
            response.raise_for_status()
            if urlparse(response.url).hostname not in ALLOWED_HOSTS:
                raise VideoDownloadError("Download redirected to an untrusted host.")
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
    except VideoDownloadError:
        target.unlink(missing_ok=True)
        raise
    except requests.RequestException as exc:
        target.unlink(missing_ok=True)
        raise VideoDownloadError(f"Video download failed: {exc}") from exc
    if not total:
        target.unlink(missing_ok=True)
        raise VideoDownloadError("Downloaded video is empty.")
    return target
