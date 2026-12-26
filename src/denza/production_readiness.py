"""Minimal production health probes for DENZA deployments.

Mount health_app() at the host application's health route. The readiness
probe reports configuration state only; it never returns secret values.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from urllib.parse import urlparse


def readiness_report(environ=None):
    """Return a sanitized readiness report using deployment environment values."""
    env = os.environ if environ is None else environ
    checks = {}

    secret = str(env.get("DENZA_SESSION_SECRET", ""))
    checks["session_secret"] = len(secret) >= 32

    public_url = str(env.get("DENZA_PUBLIC_BASE_URL", "")).strip()
    try:
        parsed = urlparse(public_url)
        hostname = parsed.hostname
        port = parsed.port
        has_credentials = parsed.username is not None or parsed.password is not None
        is_local = hostname in {"localhost", "127.0.0.1", "::1"}
        valid_https = (
            parsed.scheme == "https" and bool(hostname)
            and port in (None, 443) and not has_credentials
        )
        valid_local = (
            is_local and parsed.scheme in {"http", "https"}
            and port in (None, 80, 443) and not has_credentials
        )
        checks["public_https_url"] = bool(valid_https or valid_local)
    except ValueError:
        checks["public_https_url"] = False

    root = str(env.get("DENZA_MEDIA_STORAGE_ROOT", "")).strip()
    try:
        storage = Path(root).expanduser() if root else None
        checks["media_storage_directory"] = bool(
            storage and storage.is_dir() and os.access(str(storage), os.W_OK)
        )
    except (OSError, ValueError):
        checks["media_storage_directory"] = False

    ready = all(checks.values())
    return {"status": "ready" if ready else "not_ready", "checks": checks}


def health_app(environ, start_response):
    """WSGI health application supporting /health/live and /health/ready."""
    path = str(environ.get("PATH_INFO", "")).rstrip("/") or "/"
    if path == "/health/live":
        status = "200 OK"
        payload = {"status": "alive"}
    elif path == "/health/ready":
        report = readiness_report()
        status = "200 OK" if report["status"] == "ready" else "503 Service Unavailable"
        payload = report
    else:
        status = "404 Not Found"
        payload = {"error": "not_found"}

    body = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    start_response(status, [
        ("Content-Type", "application/json; charset=utf-8"),
        ("Content-Length", str(len(body))),
        ("Cache-Control", "no-store"),
        ("X-Content-Type-Options", "nosniff"),
    ])
    return [body]
