"""OAuth authorization-code exchanges and stable provider identity resolution.

Network access is injected for deterministic tests. Provider identity is fetched
from the provider's authenticated userinfo endpoint; client-supplied account IDs
are never accepted. Secrets remain in the host's secret manager/environment.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Callable, Mapping
from urllib.parse import urlencode


class OAuthProviderError(RuntimeError):
    pass


_PROVIDER_CONFIG = {
    "google": {
        "token_url": "https://oauth2.googleapis.com/token",
        "identity_url": "https://openidconnect.googleapis.com/v1/userinfo",
        "subject_field": "sub",
        "email_field": "email",
    },
    "meta": {
        "token_url": "https://graph.facebook.com/v21.0/oauth/access_token",
        "identity_url": "https://graph.facebook.com/v21.0/me",
        "subject_field": "id",
        "email_field": "email",
    },
}


class OAuthProviderAdapter:
    """Exchange one authorization code and map provider identity to DENZA account.

    The mapper must enforce account-linking policy (including uniqueness and
    explicit user consent) and return a validated DENZA account ID.
    """

    def __init__(
        self, provider: str, *, client_id: str, client_secret: str,
        redirect_uri: str, account_mapper: Callable[[str, str, str | None], str],
        http_session, timeout_seconds: int = 20,
    ):
        if provider not in _PROVIDER_CONFIG:
            raise ValueError("unsupported OAuth provider")
        for name, value in (("client_id", client_id), ("client_secret", client_secret),
                            ("redirect_uri", redirect_uri)):
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{name} is required")
        if not callable(account_mapper) or not callable(getattr(http_session, "post", None)) or not callable(getattr(http_session, "get", None)):
            raise TypeError("account mapper and HTTP session are required")
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, int) or not 1 <= timeout_seconds <= 60:
            raise ValueError("timeout_seconds must be between 1 and 60")
        self.provider = provider
        self.client_id = client_id.strip()
        self.client_secret = client_secret.strip()
        self.redirect_uri = redirect_uri.strip()
        self.account_mapper = account_mapper
        self.http = http_session
        self.timeout = timeout_seconds
        self.config = _PROVIDER_CONFIG[provider]

    def exchange_and_resolve_account(self, code: str, code_verifier: str) -> str:
        if not isinstance(code, str) or not code or len(code) > 4096:
            raise OAuthProviderError("authorization code invalid")
        if not isinstance(code_verifier, str) or not 43 <= len(code_verifier) <= 128:
            raise OAuthProviderError("PKCE verifier invalid")
        payload = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "code": code,
            "redirect_uri": self.redirect_uri,
            "grant_type": "authorization_code",
            "code_verifier": code_verifier,
        }
        try:
            token_response = self.http.post(
                self.config["token_url"], data=payload, timeout=self.timeout
            )
            token_response.raise_for_status()
            token_data = token_response.json()
            if not isinstance(token_data, Mapping):
                raise OAuthProviderError("token response malformed")
            access_token = token_data.get("access_token")
            if not isinstance(access_token, str) or not access_token.strip():
                raise OAuthProviderError("provider returned no access token")
            expires_in = token_data.get("expires_in")
            if isinstance(expires_in, bool) or not isinstance(expires_in, (int, float)) or not 1 <= expires_in <= 365 * 24 * 3600:
                raise OAuthProviderError("provider token expiry invalid")
            identity_response = self.http.get(
                self.config["identity_url"],
                headers={"Authorization": f"Bearer {access_token}"},
                params={"fields": "id,name,email"} if self.provider == "meta" else None,
                timeout=self.timeout,
            )
            identity_response.raise_for_status()
            identity = identity_response.json()
        except OAuthProviderError:
            raise
        except Exception as exc:
            raise OAuthProviderError("provider exchange or identity verification failed") from exc
        if not isinstance(identity, Mapping):
            raise OAuthProviderError("provider identity response malformed")
        subject = identity.get(self.config["subject_field"])
        email = identity.get(self.config["email_field"])
        if not isinstance(subject, str) or not subject.strip() or len(subject) > 256:
            raise OAuthProviderError("provider stable subject missing")
        if email is not None and (not isinstance(email, str) or len(email) > 320):
            raise OAuthProviderError("provider email malformed")
        try:
            account_id = self.account_mapper(self.provider, subject, email)
        except Exception as exc:
            raise OAuthProviderError("provider identity could not be linked to a DENZA account") from exc
        if not isinstance(account_id, str) or not account_id.strip():
            raise OAuthProviderError("account mapper returned no account")
        return account_id
