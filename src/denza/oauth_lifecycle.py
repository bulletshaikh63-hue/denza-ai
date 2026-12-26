"""OAuth token lifecycle helpers. Refresh is injected; no credentials are stored here."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable, Mapping, Any


def token_is_expired(expires_at: str | None, *, now: datetime | None = None,
                     leeway_seconds: int = 120) -> bool:
    if not isinstance(expires_at, str) or not expires_at.strip():
        return True
    try:
        expiry = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError, AttributeError):
        return True
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    try:
        leeway = max(0, int(leeway_seconds))
    except (TypeError, ValueError, OverflowError):
        leeway = 120
    return (expiry - current).total_seconds() <= leeway


def refresh_if_needed(token_record: Mapping[str, Any], refresh: Callable[[], Mapping[str, Any]],
                      *, now: datetime | None = None) -> dict:
    """Return refresh status; caller owns secure persistence of returned tokens.

    OAuth providers commonly omit refresh_token from a refresh response when the
    existing refresh token remains valid. Merge the response over the stored
    record so that rotation is honored when supplied, but an omitted refresh
    token does not silently destroy the credential needed for the next refresh.
    """
    if not isinstance(token_record, Mapping):
        return {"status": "reauthorization_required", "reason": "token_record_invalid"}
    access_token = token_record.get("access_token")
    if not isinstance(access_token, str) or not access_token.strip():
        return {"status": "reauthorization_required", "reason": "access_token_missing"}
    if not token_is_expired(token_record.get("expires_at"), now=now):
        return {"status": "valid", "expires_at": token_record.get("expires_at")}
    if not callable(refresh):
        return {"status": "reauthorization_required", "reason": "refresh_unavailable"}
    try:
        refreshed = refresh()
        if not isinstance(refreshed, Mapping):
            return {"status": "reauthorization_required", "reason": "refresh_response_invalid"}
        updated = dict(token_record)
        updated.update(refreshed)
    except Exception:
        return {"status": "reauthorization_required", "reason": "refresh_failed"}
    new_access_token = updated.get("access_token")
    if not isinstance(new_access_token, str) or not new_access_token.strip():
        return {"status": "reauthorization_required", "reason": "refresh_returned_no_token"}
    return {"status": "refreshed", "token_record": updated}



# OAuth authorization-request primitives. Persist state server-side per browser
# session; callers must bind it to the initiating user/session and expire it.
import base64
import hashlib
import hmac
import secrets


def generate_oauth_state() -> str:
    """Generate a high-entropy, URL-safe CSRF state value."""
    return secrets.token_urlsafe(32)


def verify_oauth_state(expected: str, received: str) -> bool:
    """Compare callback state without leaking prefix/timing information."""
    if not isinstance(expected, str) or not isinstance(received, str):
        return False
    if not expected or not received:
        return False
    return hmac.compare_digest(expected, received)


def create_pkce_pair() -> tuple[str, str]:
    """Return (code_verifier, S256 code_challenge) for OAuth PKCE."""
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def pkce_s256_challenge(verifier: str) -> str:
    """Derive the S256 challenge for a previously stored verifier."""
    if not isinstance(verifier, str) or not (43 <= len(verifier) <= 128):
        raise ValueError("PKCE verifier must contain 43 to 128 characters")
    try:
        encoded = verifier.encode("ascii")
    except UnicodeEncodeError as exc:
        raise ValueError("PKCE verifier must be ASCII") from exc
    digest = hashlib.sha256(encoded).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
