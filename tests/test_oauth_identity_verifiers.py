import unittest

from denza.oauth_identity_verifiers import (
    GoogleOIDCIdentityVerifier,
    MetaAccessTokenVerifier,
    OAuthIdentityVerificationError,
)


class FakeSigningKey:
    key = "public-key"


class FakeJwks:
    def __init__(self):
        self.tokens = []
    def get_signing_key_from_jwt(self, token):
        self.tokens.append(token)
        return FakeSigningKey()


class FakeJWT:
    def __init__(self, claims=None, error=None):
        self.claims = claims if claims is not None else {"iss": "https://accounts.google.com", "aud": "client",
                                 "exp": 2000000000, "iat": 1900000000, "sub": "subject"}
        self.error = error
        self.calls = []
    def decode(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        if self.error:
            raise self.error
        return self.claims


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload
    def raise_for_status(self):
        return None
    def json(self):
        return self.payload


class FakeHTTP:
    def __init__(self, payload):
        self.payload = payload
        self.calls = []
    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return FakeResponse(self.payload)


class OAuthIdentityVerifierTests(unittest.TestCase):
    def test_google_verifier_uses_jwks_and_restricts_algorithm_audience_issuer(self):
        jwks, jwt = FakeJwks(), FakeJWT()
        verifier = GoogleOIDCIdentityVerifier(jwks_client=jwks, jwt_module=jwt)
        claims = verifier("signed.jwt.token", "client")
        self.assertEqual(claims["sub"], "subject")
        self.assertEqual(jwks.tokens, ["signed.jwt.token"])
        kwargs = jwt.calls[0][1]
        self.assertEqual(kwargs["algorithms"], ["RS256"])
        self.assertEqual(kwargs["audience"], "client")
        self.assertEqual(kwargs["issuer"], list(GoogleOIDCIdentityVerifier.ISSUERS))
        self.assertEqual(set(kwargs["options"]["require"]), {"exp", "iat", "sub", "aud", "iss"})

    def test_google_verifier_fails_closed_on_signature_or_claim_error(self):
        verifier = GoogleOIDCIdentityVerifier(jwks_client=FakeJwks(), jwt_module=FakeJWT(error=ValueError("bad signature")))
        with self.assertRaises(OAuthIdentityVerificationError):
            verifier("tampered.jwt", "client")

    def test_google_verifier_rejects_non_mapping_claims(self):
        verifier = GoogleOIDCIdentityVerifier(jwks_client=FakeJwks(), jwt_module=FakeJWT(claims=[]))
        with self.assertRaises(OAuthIdentityVerificationError):
            verifier("signed.jwt", "client")

    def test_meta_verifier_calls_debug_token_and_binds_app_and_user(self):
        http = FakeHTTP({"data": {"is_valid": True, "app_id": "app-1",
                                  "user_id": "42", "expires_at": 2000000000}})
        verifier = MetaAccessTokenVerifier(app_secret="app-secret", http_session=http)
        result = verifier("user-token", {"id": "42"}, "app-1")
        self.assertEqual(result["user_id"], "42")
        url, kwargs = http.calls[0]
        self.assertEqual(url, MetaAccessTokenVerifier.DEBUG_URL)
        self.assertEqual(kwargs["params"]["input_token"], "user-token")
        self.assertEqual(kwargs["params"]["access_token"], "app-1|app-secret")

    def test_meta_verifier_rejects_invalid_or_cross_app_token(self):
        for data in (
            {"is_valid": False, "app_id": "app-1", "user_id": "42", "expires_at": 2000000000},
            {"is_valid": True, "app_id": "other", "user_id": "42", "expires_at": 2000000000},
            {"is_valid": True, "app_id": "app-1", "user_id": "other", "expires_at": 2000000000},
        ):
            verifier = MetaAccessTokenVerifier(
                app_secret="secret", http_session=FakeHTTP({"data": data})
            )
            with self.assertRaises(OAuthIdentityVerificationError):
                verifier("token", {"id": "42"}, "app-1")

    def test_meta_verifier_fails_closed_on_bad_response(self):
        verifier = MetaAccessTokenVerifier(app_secret="secret", http_session=FakeHTTP({}))
        with self.assertRaises(OAuthIdentityVerificationError):
            verifier("token", {"id": "42"}, "app-1")


if __name__ == "__main__":
    unittest.main()
