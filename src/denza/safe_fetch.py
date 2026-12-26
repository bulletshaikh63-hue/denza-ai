"""SSRF-resistant, bounded HTTP fetching for user-configured research sources."""
from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urljoin, urlsplit, urlunsplit
from collections.abc import Iterable


class UnsafeSourceURL(ValueError):
    """Raised when a source URL could reach a non-public or unsupported target."""


_REDIRECTS = {301, 302, 303, 307, 308}


def _host_allowed(host: str, allowed_hosts: Iterable[str] | None) -> bool:
    if allowed_hosts is None:
        return True
    rules = {str(item).strip().lower().rstrip(".") for item in allowed_hosts if str(item).strip()}
    return any(host == rule or host.endswith("." + rule) for rule in rules)


def validate_public_url(url: str, *, allowed_hosts: Iterable[str] | None = None) -> str:
    """Normalize an HTTP(S) URL after rejecting local and non-public destinations."""
    if not isinstance(url, str) or not url or len(url) > 4096:
        raise UnsafeSourceURL("Invalid source URL")
    if any(ord(char) < 32 or ord(char) == 127 for char in url) or "\\" in url:
        raise UnsafeSourceURL("Control characters and backslashes are not allowed")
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
        raw_host = parts.hostname.rstrip(".").lower()
        try:
            host = raw_host.encode("idna").decode("ascii")
        except UnicodeError:
            raise UnsafeSourceURL("Invalid source hostname") from None
        if not host or host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
            raise UnsafeSourceURL("Local source hosts are not allowed")
        if not _host_allowed(host, allowed_hosts):
            raise UnsafeSourceURL("Source host is not in the configured allowlist")
        try:
            addresses = [ipaddress.ip_address(host)]
        except ValueError:
            try:
                records = socket.getaddrinfo(host, allowed_port, type=socket.SOCK_STREAM)
                addresses = [ipaddress.ip_address(item[4][0]) for item in records]
            except (OSError, ValueError):
                raise UnsafeSourceURL("Source host could not be resolved") from None
        if not addresses or any(
            not address.is_global or address.is_multicast or address.is_unspecified
            for address in addresses
        ):
            raise UnsafeSourceURL("Source host must resolve only to public unicast IP addresses")
        netloc = f"[{host}]" if ":" in host else host
        if parts.port:
            netloc += f":{parts.port}"
        return urlunsplit((scheme, netloc, parts.path or "/", parts.query, ""))
    except ValueError as exc:
        if isinstance(exc, UnsafeSourceURL):
            raise
        raise UnsafeSourceURL("Malformed source URL") from None


def safe_get(
    session,
    url: str,
    *,
    timeout: int = 15,
    max_bytes: int = 2_000_000,
    max_redirects: int = 4,
    allowed_hosts: Iterable[str] | None = None,
    allowed_content_types: Iterable[str] | None = None,
):
    """GET a public URL with redirect, host, timeout, type and size limits."""
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or timeout <= 0:
        raise ValueError("timeout must be a positive number")
    if isinstance(max_bytes, bool) or not isinstance(max_bytes, int) or max_bytes <= 0:
        raise ValueError("max_bytes must be a positive integer")
    if isinstance(max_redirects, bool) or not isinstance(max_redirects, int) or not 0 <= max_redirects <= 10:
        raise ValueError("max_redirects must be an integer from 0 to 10")

    current = validate_public_url(url, allowed_hosts=allowed_hosts)
    for hop in range(max_redirects + 1):
        response = session.get(
            current,
            timeout=timeout,
            allow_redirects=False,
            stream=True,
            headers={"Accept-Encoding": "identity"},
        )
        if response.status_code in _REDIRECTS:
            location = response.headers.get("Location")
            response.close()
            if not location or hop >= max_redirects:
                raise UnsafeSourceURL("Source redirect limit reached or Location missing")
            current = validate_public_url(
                urljoin(current, location), allowed_hosts=allowed_hosts
            )
            continue
        try:
            response.raise_for_status()
            content_length = response.headers.get("Content-Length")
            if content_length:
                try:
                    declared_length = int(content_length)
                except (TypeError, ValueError):
                    raise UnsafeSourceURL("Invalid source Content-Length") from None
                if declared_length < 0 or declared_length > max_bytes:
                    raise UnsafeSourceURL("Source response exceeds size limit")
            if allowed_content_types is not None:
                content_type = response.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
                allowed = {str(item).split(";", 1)[0].strip().lower() for item in allowed_content_types}
                if content_type not in allowed:
                    raise UnsafeSourceURL("Source response content type is not allowed")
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
