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
    """Return refresh status; caller owns secure persistence of returned tokens."""
    if not token_record.get("access_token"):
        return {"status": "reauthorization_required", "reason": "access_token_missing"}
    if not token_is_expired(token_record.get("expires_at"), now=now):
        return {"status": "valid", "expires_at": token_record.get("expires_at")}
    if not callable(refresh):
        return {"status": "reauthorization_required", "reason": "refresh_unavailable"}
    try:
        updated = dict(refresh())
    except Exception:
        return {"status": "reauthorization_required", "reason": "refresh_failed"}
    if not updated.get("access_token"):
        return {"status": "reauthorization_required", "reason": "refresh_returned_no_token"}
    return {"status": "refreshed", "token_record": updated}
