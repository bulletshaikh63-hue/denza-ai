"""Authenticated, bounded downloader for user-owned GitHub Release video assets."""
from pathlib import Path
from urllib.parse import quote, unquote, urlparse
import os

import requests

MAX_VIDEO_BYTES = 500 * 1024 * 1024
ALLOWED_HOSTS = {"api.github.com", "github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"}
ALLOWED_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm"}


class VideoDownloadError(RuntimeError):
    pass


def _asset_response(url: str, parsed, token: str | None):
    """Resolve a release URL to its asset and use a workflow token for private repos."""
    parts = [unquote(part) for part in parsed.path.strip("/").split("/")]
    if len(parts) < 6 or parts[2:4] != ["releases", "download"]:
        raise VideoDownloadError("Use a complete GitHub Release asset URL.")
    owner, repo, _, _, tag = parts[:5]
    filename = "/".join(parts[5:])
    expected_repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    if token and (not expected_repo or f"{owner}/{repo}".casefold() != expected_repo.casefold()):
        raise VideoDownloadError("Authenticated source URL must belong to the workflow repository.")
    if not owner or not repo or not tag or not filename:
        raise VideoDownloadError("GitHub Release URL is incomplete.")
    if token:
        api = f"https://api.github.com/repos/{quote(owner)}/{quote(repo)}/releases/tags/{quote(tag, safe='')}"
        headers = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        try:
            release = requests.get(api, headers=headers, timeout=(15, 30))
            release.raise_for_status()
            assets = release.json().get("assets", [])
            asset = next((item for item in assets if item.get("name") == filename), None)
            if not asset:
                raise VideoDownloadError("Release asset was not found in the connected repository.")
            return requests.get(
                f"https://api.github.com/repos/{quote(owner)}/{quote(repo)}/releases/assets/{asset['id']}",
                headers={**headers, "Accept": "application/octet-stream"},
                stream=True,
                timeout=(15, 90),
                allow_redirects=True,
            )
        except VideoDownloadError:
            raise
        except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
            raise VideoDownloadError(f"Authenticated GitHub Release lookup failed: {exc}") from exc
    return requests.get(url, stream=True, timeout=(15, 90), allow_redirects=True)


def download_release_video(
    url: str,
    destination: str | Path,
    max_bytes: int = MAX_VIDEO_BYTES,
    token: str | None = None,
) -> Path:
    parsed = urlparse(url.strip())
    if parsed.scheme != "https" or parsed.hostname != "github.com" or "/releases/download/" not in parsed.path:
        raise VideoDownloadError("Only HTTPS GitHub Release asset URLs are accepted.")
    if Path(parsed.path).suffix.lower() not in ALLOWED_SUFFIXES:
        raise VideoDownloadError("Use an MP4, MOV, MKV or WebM release asset.")
    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    total = 0
    token = token or os.environ.get("GITHUB_TOKEN")
    try:
        with _asset_response(url, parsed, token) as response:
            response.raise_for_status()
            final_url = urlparse(response.url)
            if final_url.scheme != "https" or final_url.hostname not in ALLOWED_HOSTS:
                raise VideoDownloadError("Download redirected to an untrusted host or insecure URL.")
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
