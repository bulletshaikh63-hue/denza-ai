"""Authenticated WSGI endpoint for private DENZA video previews.

This is an embeddable API boundary, not a deployed server. The host application
must provide trusted authentication and account-to-job authorization callbacks.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Callable, Iterable

from .media_store import MediaAccessError, media_vault_root, open_job_media

_RANGE = re.compile(r"^bytes=(\d*)-(\d*)$")


def _range_bounds(header: str, size: int) -> tuple[int, int] | None:
    """Return an inclusive single byte range; reject malformed/multiple ranges."""
    if not header:
        return None
    match = _RANGE.fullmatch(header.strip())
    if not match or (not match.group(1) and not match.group(2)) or "," in header:
        raise ValueError("Invalid byte range")
    first, last = match.groups()
    if not first:
        suffix = int(last)
        if suffix <= 0:
            raise ValueError("Invalid suffix range")
        start = max(0, size - suffix)
        end = size - 1
    else:
        start = int(first)
        end = min(int(last), size - 1) if last else size - 1
    if start >= size or start > end:
        raise ValueError("Unsatisfiable byte range")
    return start, end


class PrivateMediaWSGI:
    """WSGI app exposing GET/HEAD /api/media/<job_id> behind host auth.

    authenticate(environ) must return the authenticated account ID or None.
    authorize(account_id, job_id) must verify that account owns/can access job.
    Both callbacks must consult the host's real identity/tenant store.
    """

    def __init__(
        self,
        *,
        authenticate: Callable[[dict], str | None],
        authorize: Callable[[str, str], bool],
        vault_root: str | Path | None = None,
    ) -> None:
        if not callable(authenticate) or not callable(authorize):
            raise TypeError("Authentication and authorization callbacks are required")
        self.authenticate = authenticate
        self.authorize = authorize
        self.vault_root = Path(vault_root) if vault_root is not None else media_vault_root(
            Path.cwd() / "private_media"
        )

    @staticmethod
    def _response(start_response, status: str, headers: list[tuple[str, str]],
                  body: Iterable[bytes] = ()):
        base = [
            ("Cache-Control", "private, no-store"),
            ("X-Content-Type-Options", "nosniff"),
            ("Content-Security-Policy", "default-src 'none'; media-src 'self'"),
            ("Vary", "Cookie, Authorization"),
        ]
        start_response(status, base + headers)
        return body

    def __call__(self, environ: dict, start_response):
        method = environ.get("REQUEST_METHOD", "GET").upper()
        if method not in {"GET", "HEAD"}:
            return self._response(start_response, "405 Method Not Allowed",
                                  [("Allow", "GET, HEAD"), ("Content-Length", "0")])
        path = environ.get("PATH_INFO", "")
        prefix = "/api/media/"
        job_id = path[len(prefix):] if path.startswith(prefix) else ""
        if not job_id or "/" in job_id:
            return self._response(start_response, "404 Not Found", [("Content-Length", "0")])
        try:
            account_id = self.authenticate(environ)
        except Exception:
            account_id = None
        if not isinstance(account_id, str) or not account_id.strip():
            return self._response(start_response, "401 Unauthorized",
                                  [("WWW-Authenticate", "Bearer"), ("Content-Length", "0")])
        try:
            media_path = open_job_media(
                self.vault_root, job_id, account_id=account_id, authorize=self.authorize
            )
        except MediaAccessError:
            return self._response(start_response, "404 Not Found", [("Content-Length", "0")])
        except (FileNotFoundError, ValueError):
            return self._response(start_response, "404 Not Found", [("Content-Length", "0")])

        size = media_path.stat().st_size
        range_header = environ.get("HTTP_RANGE", "")
        try:
            bounds = _range_bounds(range_header, size)
        except ValueError:
            return self._response(start_response, "416 Range Not Satisfiable",
                                  [("Content-Range", f"bytes */{size}"),
                                   ("Content-Length", "0")])
        start = bounds[0] if bounds else 0
        end = bounds[1] if bounds else size - 1
        length = max(0, end - start + 1)
        status = "206 Partial Content" if bounds else "200 OK"
        headers = [
            ("Content-Type", "video/mp4"),
            ("Content-Length", str(length)),
            ("Accept-Ranges", "bytes"),
            ("Content-Disposition", 'inline; filename="denza-preview.mp4"'),
        ]
        if bounds:
            headers.append(("Content-Range", f"bytes {start}-{end}/{size}"))
        if method == "HEAD":
            return self._response(start_response, status, headers)

        def stream():
            with media_path.open("rb") as handle:
                handle.seek(start)
                remaining = length
                while remaining:
                    chunk = handle.read(min(64 * 1024, remaining))
                    if not chunk:
                        break
                    remaining -= len(chunk)
                    yield chunk

        return self._response(start_response, status, headers, stream())


def create_private_media_app(*, authenticate, authorize, vault_root=None):
    """Factory for mounting the endpoint in a trusted WSGI host."""
    return PrivateMediaWSGI(
        authenticate=authenticate, authorize=authorize, vault_root=vault_root
    )
