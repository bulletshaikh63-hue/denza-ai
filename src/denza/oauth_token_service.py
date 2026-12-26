"""Account-scoped orchestration for OAuth credential refresh and disconnect."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Mapping

from .oauth_credentials import OAuthCredentialError, OAuthCredentialStore
from .oauth_token_lifecycle import OAuthTokenOperationError
from .session_registry import SessionRegistry


class OAuthTokenServiceError(RuntimeError):
    pass


class OAuthTokenService:
    """Coordinates provider calls with encrypted persistence and local revocation.

    Provider adapters are injected by the host. Refresh results are persisted
    before being returned. Disconnect revokes local credentials and all account
    sessions before attempting remote provider revocation (fail closed locally).
    """

    def __init__(self, credentials: OAuthCredentialStore, sessions: SessionRegistry,
                 adapters: Mapping[str, object], *, refresh_skew_seconds: int = 300):
        if not all(callable(getattr(credentials, name, None)) for name in ("get", "revoke")):
            raise TypeError("credential store must provide get, put, and revoke")
        if not callable(getattr(sessions, "revoke_account", None)):
            raise TypeError("session registry must provide revoke_account")
        if not isinstance(adapters, Mapping) or not adapters:
            raise TypeError("provider adapters are required")
        if isinstance(refresh_skew_seconds, bool) or not isinstance(refresh_skew_seconds, int) or not 0 <= refresh_skew_seconds <= 3600:
            raise ValueError("refresh skew must be between 0 and 3600 seconds")
        for provider, adapter in adapters.items():
            if provider not in {"google", "meta"} or getattr(adapter, "provider", None) != provider:
                raise ValueError("provider adapter mapping mismatch")
        self.credentials = credentials
        self.sessions = sessions
        self.adapters = dict(adapters)
        self.refresh_skew = refresh_skew_seconds

    def get_valid_token(self, account_id: str, provider: str, provider_subject: str) -> dict:
        adapter = self.adapters.get(provider)
        if adapter is None:
            raise OAuthTokenServiceError("provider adapter unavailable")
        record = self.credentials.get(account_id, provider, provider_subject)
        if record is None:
            raise OAuthTokenServiceError("credential unavailable; reconnect required")
        try:
            expiry = datetime.fromisoformat(record["expires_at"].replace("Z", "+00:00"))
            if expiry.tzinfo is None:
                raise ValueError("timezone required")
        except (KeyError, TypeError, ValueError) as exc:
            raise OAuthTokenServiceError("stored credential expiry invalid") from exc
        if expiry <= datetime.now(timezone.utc) + timedelta(seconds=self.refresh_skew):
            try:
                updated = adapter.refresh(record)
                persist = getattr(self.credentials, "put", None)
                if not callable(persist):
                    raise OAuthTokenServiceError("credential store cannot persist refreshed tokens")
                persist(account_id, provider, provider_subject, updated)
                record = updated
            except (OAuthTokenOperationError, OAuthCredentialError, Exception) as exc:
                raise OAuthTokenServiceError("credential refresh failed; reconnect may be required") from exc
        return record

    def disconnect(self, account_id: str, provider: str, provider_subject: str) -> None:
        adapter = self.adapters.get(provider)
        if adapter is None:
            raise OAuthTokenServiceError("provider adapter unavailable")
        record = None
        read_error = None
        try:
            record = self.credentials.get(account_id, provider, provider_subject)
        except Exception as exc:
            # A KMS outage must not prevent local sign-out/disconnect.
            read_error = exc
        # Attempt both local invalidation operations independently. A failure
        # in one local store must not prevent revoking server-side sessions.
        local_errors = []
        try:
            self.sessions.revoke_account(account_id)
        except Exception as exc:
            local_errors.append(exc)
        try:
            self.credentials.revoke(account_id, provider, provider_subject)
        except Exception as exc:
            local_errors.append(exc)
        if local_errors:
            raise OAuthTokenServiceError(
                "provider disconnect incomplete; local invalidation store failed"
            ) from local_errors[0]
        if read_error is not None:
            raise OAuthTokenServiceError(
                "local credential and sessions revoked; provider token unavailable for remote revocation"
            ) from read_error
        if record is None:
            return
        try:
            adapter.revoke(record["access_token"])
        except Exception as exc:
            raise OAuthTokenServiceError(
                "local credential and sessions revoked; remote provider revocation failed"
            ) from exc
