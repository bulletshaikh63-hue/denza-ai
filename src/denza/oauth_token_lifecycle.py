"""Provider-specific OAuth token refresh and revocation operations.

Tokens are returned to the caller for immediate KMS-backed persistence. This
module never stores credentials or logs token values.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Mapping


class OAuthTokenOperationError(RuntimeError):
    pass


class OAuthTokenLifecycleAdapter:
    def __init__(self, provider: str, *, client_id: str, client_secret: str,
                 http_session, timeout_seconds: int = 20):
        if provider not in {"google", "meta"}:
            raise ValueError("unsupported OAuth provider")
        if not isinstance(client_id, str) or not client_id.strip():
            raise ValueError("client_id is required")
        if not isinstance(client_secret, str) or not client_secret.strip():
            raise ValueError("client_secret is required")
        if (not callable(getattr(http_session, "post", None))
                or not callable(getattr(http_session, "get", None))
                or not callable(getattr(http_session, "delete", None))):
            raise TypeError("HTTP session must support POST, GET, and DELETE")
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, int) or not 1 <= timeout_seconds <= 60:
            raise ValueError("timeout_seconds must be between 1 and 60")
        self.provider = provider
        self.client_id = client_id.strip()
        self.client_secret = client_secret.strip()
        self.http = http_session
        self.timeout = timeout_seconds

    @staticmethod
    def _expiry(expires_in):
        if isinstance(expires_in, bool) or not isinstance(expires_in, (int, float)) or not 1 <= expires_in <= 365 * 24 * 3600:
            raise OAuthTokenOperationError("provider token expiry invalid")
        return (datetime.now(timezone.utc) + timedelta(seconds=expires_in)).isoformat()

    def refresh(self, token_record: Mapping) -> dict:
        if not isinstance(token_record, Mapping):
            raise OAuthTokenOperationError("token record invalid")
        refresh_token = token_record.get("refresh_token")
        if not isinstance(refresh_token, str) or not refresh_token.strip():
            raise OAuthTokenOperationError("refresh token unavailable; reauthorization required")
        if self.provider == "google":
            url = "https://oauth2.googleapis.com/token"
            data = {
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            }
        else:
            # Meta uses long-lived token exchange rather than a standard
            # refresh-token grant. Preserve this provider distinction.
            url = "https://graph.facebook.com/v21.0/oauth/access_token"
            data = {
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "fb_exchange_token": refresh_token,
                "grant_type": "fb_exchange_token",
            }
        try:
            if self.provider == "google":
                response = self.http.post(url, data=data, timeout=self.timeout)
            else:
                # Meta documents long-lived token exchange on GET oauth/access_token.
                response = self.http.get(url, params=data, timeout=self.timeout)
            response.raise_for_status()
            payload = response.json()
        except Exception as exc:
            raise OAuthTokenOperationError("provider token refresh/exchange failed") from exc
        if not isinstance(payload, Mapping):
            raise OAuthTokenOperationError("provider token response malformed")
        access = payload.get("access_token")
        if not isinstance(access, str) or not access.strip():
            raise OAuthTokenOperationError("provider returned no access token")
        result = dict(token_record)
        result["access_token"] = access
        result["expires_at"] = self._expiry(payload.get("expires_in"))
        rotated = payload.get("refresh_token")
        if rotated is not None:
            if not isinstance(rotated, str) or not rotated.strip():
                raise OAuthTokenOperationError("provider returned invalid rotated refresh token")
            result["refresh_token"] = rotated
        if isinstance(payload.get("scope"), str):
            result["scopes"] = [s for s in payload["scope"].split() if s]
        return result

    def revoke(self, access_token: str) -> bool:
        if not isinstance(access_token, str) or not access_token.strip():
            raise OAuthTokenOperationError("access token required")
        try:
            if self.provider == "google":
                response = self.http.post(
                    "https://oauth2.googleapis.com/revoke",
                    data={"token": access_token}, timeout=self.timeout,
                )
            else:
                response = self.http.delete(
                    "https://graph.facebook.com/v21.0/me/permissions",
                    params={"access_token": access_token}, timeout=self.timeout,
                )
            response.raise_for_status()
        except Exception as exc:
            raise OAuthTokenOperationError("provider token revocation failed") from exc
        return True
