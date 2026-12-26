"""Configurable WSGI request-boundary protections for DENZA deployments."""
from __future__ import annotations

import json
import uuid
from urllib.parse import urlsplit


class SecurityMiddleware:
    """Apply conservative request and response protections around a WSGI app.

    Configure allowed_hosts and allowed_origins with exact deployment values.
    HTTPS is checked using wsgi.url_scheme; proxy deployments must configure
    their trusted ingress to set that value rather than trusting client headers.
    """

    BODY_METHODS = frozenset({"POST", "PUT", "PATCH"})

    def __init__(
        self,
        app,
        *,
        max_body_bytes=25 * 1024 * 1024,
        allowed_hosts=None,
        allowed_origins=None,
        require_https=True,
        private_prefix="/api/private-media",
    ):
        if isinstance(max_body_bytes, bool) or not isinstance(max_body_bytes, int) or max_body_bytes < 1:
            raise ValueError("max_body_bytes must be a positive integer")
        self.app = app
        self.max_body_bytes = max_body_bytes
        self.allowed_hosts = frozenset(h.lower() for h in (allowed_hosts or ()))
        self.allowed_origins = frozenset(allowed_origins or ())
        self.require_https = bool(require_https)
        self.private_prefix = private_prefix.rstrip("/") or "/"

    @staticmethod
    def _response(start_response, status, payload):
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        start_response(status, [
            ("Content-Type", "application/json; charset=utf-8"),
            ("Content-Length", str(len(body))),
            ("Cache-Control", "no-store"),
            ("X-Content-Type-Options", "nosniff"),
        ])
        return [body]

    def __call__(self, environ, start_response):
        path = str(environ.get("PATH_INFO", "/"))
        method = str(environ.get("REQUEST_METHOD", "GET")).upper()

        if self.require_https and environ.get("wsgi.url_scheme", "http") != "https":
            return self._response(start_response, "400 Bad Request", {"error": "https_required"})

        if self.allowed_hosts:
            raw_host = str(environ.get("HTTP_HOST") or environ.get("SERVER_NAME") or "")
            try:
                host = urlsplit("//" + raw_host).hostname
            except ValueError:
                host = None
            if not host or host.lower() not in self.allowed_hosts:
                return self._response(start_response, "400 Bad Request", {"error": "invalid_host"})

        origin = environ.get("HTTP_ORIGIN")
        if origin and self.allowed_origins and origin not in self.allowed_origins:
            return self._response(start_response, "403 Forbidden", {"error": "origin_not_allowed"})

        raw_length = environ.get("CONTENT_LENGTH", "")
        if raw_length:
            try:
                length = int(raw_length)
                if length < 0:
                    raise ValueError
            except (TypeError, ValueError):
                return self._response(start_response, "400 Bad Request", {"error": "invalid_content_length"})
            if length > self.max_body_bytes:
                return self._response(start_response, "413 Payload Too Large", {"error": "request_too_large"})
        elif method in self.BODY_METHODS:
            # WSGI servers should provide a length after transfer decoding. Refuse
            # ambiguous body-bearing requests rather than pass an unbounded stream.
            return self._response(start_response, "411 Length Required", {"error": "content_length_required"})

        request_id = uuid.uuid4().hex
        environ["denza.request_id"] = request_id
        environ.pop("HTTP_X_REQUEST_ID", None)

        private = path == self.private_prefix or path.startswith(self.private_prefix + "/")

        def secured_start_response(status, headers, exc_info=None):
            result = list(headers)
            existing = {key.lower() for key, _ in result}
            security_headers = [
                ("X-Content-Type-Options", "nosniff"),
                ("X-Frame-Options", "DENY"),
                ("Referrer-Policy", "strict-origin-when-cross-origin"),
                ("Permissions-Policy", "camera=(), microphone=(), geolocation=()"),
                ("X-Request-ID", request_id),
            ]
            if private:
                security_headers.append(("Cache-Control", "no-store"))
            for key, value in security_headers:
                if key.lower() not in existing:
                    result.append((key, value))
            return start_response(status, result, exc_info)

        return self.app(environ, secured_start_response)
