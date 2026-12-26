"""Concrete provider identity verifiers for Google OIDC and Meta Graph.

Google JWT signature verification is delegated to PyJWT's cached JWKS client.
Meta token introspection is performed against the official Graph debug_token
endpoint using an app access token. HTTP is injectable for deterministic tests.
"""
from __future__ import annotations

from typing import Mapping


class OAuthIdentityVerificationError(RuntimeError):
    pass


class GoogleOIDCIdentityVerifier:
    JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"
    ISSUERS = ("https://accounts.google.com", "accounts.google.com")

    def __init__(self, *, jwks_client=None, jwt_module=None, leeway_seconds: int = 60):
        if isinstance(leeway_seconds, bool) or not isinstance(leeway_seconds, int) or not 0 <= leeway_seconds <= 300:
            raise ValueError("leeway_seconds must be between 0 and 300")
        if jwks_client is None or jwt_module is None:
            try:
                import jwt
                from jwt import PyJWKClient
            except ImportError as exc:
                raise OAuthIdentityVerificationError("PyJWT[crypto] dependency is required") from exc
            jwt_module = jwt
            jwks_client = PyJWKClient(self.JWKS_URL, cache_jwk_set=True, lifespan=300)
        if not callable(getattr(jwks_client, "get_signing_key_from_jwt", None)):
            raise TypeError("JWKS client is invalid")
        if not callable(getattr(jwt_module, "decode", None)):
            raise TypeError("JWT module is invalid")
        self.jwks = jwks_client
        self.jwt = jwt_module
        self.leeway = leeway_seconds

    def __call__(self, id_token: str, client_id: str) -> Mapping:
        if not isinstance(id_token, str) or not id_token or len(id_token) > 16384:
            raise OAuthIdentityVerificationError("Google ID token is invalid")
        if not isinstance(client_id, str) or not client_id:
            raise OAuthIdentityVerificationError("Google client ID is required")
        try:
            signing_key = self.jwks.get_signing_key_from_jwt(id_token)
            claims = self.jwt.decode(
                id_token,
                signing_key.key,
                algorithms=["RS256"],
                audience=client_id,
                issuer=list(self.ISSUERS),
                leeway=self.leeway,
                options={"require": ["exp", "iat", "sub", "aud", "iss"]},
            )
        except Exception as exc:
            raise OAuthIdentityVerificationError("Google ID-token signature or claims validation failed") from exc
        if not isinstance(claims, Mapping):
            raise OAuthIdentityVerificationError("Google ID-token claims are malformed")
        return claims


class MetaAccessTokenVerifier:
    DEBUG_URL = "https://graph.facebook.com/debug_token"

    def __init__(self, *, app_secret: str, http_session, timeout_seconds: int = 15):
        if not isinstance(app_secret, str) or not app_secret:
            raise ValueError("Meta app secret is required")
        if not callable(getattr(http_session, "get", None)):
            raise TypeError("HTTP session with get() is required")
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, int) or not 1 <= timeout_seconds <= 60:
            raise ValueError("timeout_seconds must be between 1 and 60")
        self.app_secret = app_secret
        self.http = http_session
        self.timeout = timeout_seconds

    def __call__(self, access_token: str, identity: Mapping, client_id: str) -> Mapping:
        if not isinstance(access_token, str) or not access_token:
            raise OAuthIdentityVerificationError("Meta access token is required")
        if not isinstance(identity, Mapping) or not isinstance(client_id, str) or not client_id:
            raise OAuthIdentityVerificationError("Meta identity and app ID are required")
        try:
            response = self.http.get(
                self.DEBUG_URL,
                params={
                    "input_token": access_token,
                    "access_token": f"{client_id}|{self.app_secret}",
                },
                timeout=self.timeout,
            )
            response.raise_for_status()
            payload = response.json()
        except Exception as exc:
            raise OAuthIdentityVerificationError("Meta token introspection failed") from exc
        if not isinstance(payload, Mapping) or not isinstance(payload.get("data"), Mapping):
            raise OAuthIdentityVerificationError("Meta token introspection response is malformed")
        data = payload["data"]
        if data.get("is_valid") is not True or data.get("app_id") != client_id:
            raise OAuthIdentityVerificationError("Meta token is invalid or belongs to another app")
        user_id = data.get("user_id")
        if not isinstance(user_id, (str, int)) or str(user_id) != str(identity.get("id")):
            raise OAuthIdentityVerificationError("Meta token user does not match /me identity")
        expires_at = data.get("expires_at")
        if isinstance(expires_at, bool) or not isinstance(expires_at, (int, float)) or expires_at < 0:
            raise OAuthIdentityVerificationError("Meta token expiry is invalid")
        return {
            "is_valid": True,
            "app_id": client_id,
            "user_id": str(user_id),
            "expires_at": expires_at,
        }
