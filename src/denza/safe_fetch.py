"""SSRF-resistant, bounded HTTP fetching for user-configured research sources."""
from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urljoin, urlsplit, urlunsplit


class UnsafeSourceURL(ValueError):
    """Raised when a source URL could reach a non-public or unsupported target."""


_REDIRECTS = {301, 302, 303, 307, 308}


def validate_public_url(url: str) -> str:
    """Return a normalized URL only when its host resolves exclusively to public IPs."""
    if not isinstance(url, str) or not url or len(url) > 4096:
        raise UnsafeSourceURL("Invalid source URL")
    try:
        parts = urlsplit(url.strip())
        scheme = parts.scheme.lower()
        if scheme not in {"http", "https"}:
            raise UnsafeSourceURL("Only HTTP(S) source URLs are supported")
        if not parts.hostname or parts.username is not None or parts.password is not None:
            raise UnsafeSourceURL("Source URL must have a public host and no credentials")
        allowed_port = 80 if scheme == "http" else 443
        if parts.port not in (None, allowed_port):
            raise UnsafeSourceURL("Non-standard source ports are not allowed")
        host = parts.hostname.rstrip(".").lower()
        if host == "localhost" or host.endswith(".localhost") or host.endswith(".local"):
            raise UnsafeSourceURL("Local source hosts are not allowed")
        try:
            addresses = [ipaddress.ip_address(host)]
        except ValueError:
            try:
                records = socket.getaddrinfo(
                    host, allowed_port, type=socket.SOCK_STREAM
                )
                addresses = [ipaddress.ip_address(item[4][0]) for item in records]
            except (OSError, ValueError):
                raise UnsafeSourceURL("Source host could not be resolved") from None
        if not addresses or any(not address.is_global for address in addresses):
            raise UnsafeSourceURL("Source host must resolve only to public IP addresses")
        netloc = f"[{host}]" if ":" in host else host
        if parts.port:
            netloc += f":{parts.port}"
        return urlunsplit((scheme, netloc, parts.path or "/", parts.query, ""))
    except ValueError as exc:
        if isinstance(exc, UnsafeSourceURL):
            raise
        raise UnsafeSourceURL("Malformed source URL") from None


def safe_get(session, url: str, *, timeout: int = 15, max_bytes: int = 2_000_000,
             max_redirects: int = 4):
    """GET a public URL, validating every redirect and enforcing a response-size ceiling."""
    current = validate_public_url(url)
    for hop in range(max_redirects + 1):
        response = session.get(current, timeout=timeout, allow_redirects=False, stream=True)
        if response.status_code in _REDIRECTS:
            location = response.headers.get("Location")
            response.close()
            if not location or hop >= max_redirects:
                raise UnsafeSourceURL("Source redirect limit reached or Location missing")
            current = validate_public_url(urljoin(current, location))
            continue
        try:
            response.raise_for_status()
            chunks = []
            total = 0
            for chunk in response.iter_content(chunk_size=65536):
                if not chunk:
                    continue
                total += len(chunk)
                if total > max_bytes:
                    raise UnsafeSourceURL("Source response exceeds size limit")
                chunks.append(chunk)
            response._content = b"".join(chunks)
            response._content_consumed = True
            return response
        except Exception:
            response.close()
            raise
    raise UnsafeSourceURL("Source redirect limit reached")
