"""Authenticated WSGI API for account-scoped private media uploads and retrieval."""
from __future__ import annotations

import json
from typing import Callable

from .media_storage import PrivateMediaStore


class PrivateMediaAPI:
    """Mount behind WSGI; identity comes only from a trusted auth callback."""

    def __init__(self, *, store: PrivateMediaStore, authenticate: Callable[[dict], str | None],
                 max_upload_bytes: int | None = None):
        if not callable(authenticate):
            raise TypeError("authenticate callback is required")
        store_limit = getattr(store, "max_bytes", None)
        if isinstance(store_limit, bool) or not isinstance(store_limit, int) or store_limit <= 0:
            raise ValueError("store must expose a positive integer max_bytes")
        if max_upload_bytes is None:
            upload_limit = store_limit
        else:
            if isinstance(max_upload_bytes, bool) or not isinstance(max_upload_bytes, int) or max_upload_bytes <= 0:
                raise ValueError("max_upload_bytes must be a positive integer")
            if max_upload_bytes > store_limit:
                raise ValueError("max_upload_bytes cannot exceed the storage limit")
            upload_limit = max_upload_bytes
        self.store = store
        self.authenticate = authenticate
        self.max_upload_bytes = upload_limit

    @staticmethod
    def _respond(start_response, status, payload=b"", content_type="application/json"):
        headers = [
            ("Cache-Control", "private, no-store"),
            ("X-Content-Type-Options", "nosniff"),
            ("Vary", "Cookie, Authorization"),
            ("Content-Type", content_type),
            ("Content-Length", str(len(payload))),
        ]
        start_response(status, headers)
        return [payload] if payload else []

    @staticmethod
    def _json(data):
        return json.dumps(data, separators=(",", ":")).encode("utf-8")

    def __call__(self, environ, start_response):
        method = environ.get("REQUEST_METHOD", "GET").upper()
        if method not in {"POST", "GET", "HEAD", "DELETE"}:
            return self._respond(start_response, "405 Method Not Allowed", b"", "text/plain")
        try:
            account_id = self.authenticate(environ)
        except Exception:
            account_id = None
        if not isinstance(account_id, str) or not account_id.strip():
            return self._respond(start_response, "401 Unauthorized",
                                 self._json({"error": "unauthorized"}))

        path = environ.get("PATH_INFO", "")
        prefix = "/api/private-media"
        if path == prefix and method == "POST":
            try:
                raw_length = environ.get("CONTENT_LENGTH") or "0"
                length = int(raw_length)
                if length < 0:
                    raise ValueError
            except (TypeError, ValueError):
                return self._respond(start_response, "400 Bad Request",
                                     self._json({"error": "invalid content length"}))
            if length == 0:
                return self._respond(start_response, "400 Bad Request",
                                     self._json({"error": "empty upload"}))
            if length > self.max_upload_bytes:
                return self._respond(start_response, "413 Content Too Large",
                                     self._json({"error": "upload exceeds size limit"}))
            stream = environ.get("wsgi.input")
            if stream is None:
                return self._respond(start_response, "400 Bad Request",
                                     self._json({"error": "missing body"}))
            data = stream.read(length)
            if not isinstance(data, bytes) or len(data) != length:
                return self._respond(start_response, "400 Bad Request",
                                     self._json({"error": "incomplete body"}))
            try:
                record = self.store.put(
                    account_id, data,
                    filename=environ.get("HTTP_X_FILENAME", "media"),
                    content_type=environ.get("CONTENT_TYPE", "application/octet-stream"),
                )
            except (TypeError, ValueError):
                return self._respond(start_response, "400 Bad Request",
                                     self._json({"error": "invalid media"}))
            return self._respond(start_response, "201 Created", self._json(record))

        if not path.startswith(prefix + "/"):
            return self._respond(start_response, "404 Not Found",
                                 self._json({"error": "not found"}))
        media_id = path[len(prefix) + 1:]
        if not media_id or "/" in media_id:
            return self._respond(start_response, "404 Not Found",
                                 self._json({"error": "not found"}))
        if method == "DELETE":
            try:
                deleted = self.store.delete(account_id, media_id)
            except (ValueError, PermissionError):
                deleted = False
            return self._respond(
                start_response, "200 OK" if deleted else "404 Not Found",
                self._json({"deleted": bool(deleted)}),
            )
        if method in {"GET", "HEAD"}:
            try:
                data, metadata = self.store.get(account_id, media_id)
            except (KeyError, ValueError, PermissionError):
                return self._respond(start_response, "404 Not Found",
                                     self._json({"error": "not found"}))
            headers = [
                ("Cache-Control", "private, no-store"),
                ("X-Content-Type-Options", "nosniff"),
                ("Vary", "Cookie, Authorization"),
                ("Content-Type", metadata["content_type"]),
                ("Content-Length", str(len(data))),
                ("Content-Disposition", 'attachment; filename="media"'),
            ]
            start_response("200 OK", headers)
            return [] if method == "HEAD" else [data]
        return self._respond(start_response, "405 Method Not Allowed", b"", "text/plain")


def create_private_media_api(*, store, authenticate, max_upload_bytes=None):
    return PrivateMediaAPI(store=store, authenticate=authenticate,
                           max_upload_bytes=max_upload_bytes)
