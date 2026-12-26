import tempfile
import unittest
import time
from pathlib import Path

from denza.oauth_session import OAuthCallbackSessionIssuer, OAuthStateRegistry
from denza.oauth_account_links import OAuthAccountLinkError, OAuthAccountLinkRegistry
from denza.session_registry import SessionRegistry
from denza.oauth_providers import OAuthProviderAdapter, OAuthProviderError


class FakeResponse:
    def __init__(self, data):
        self.data = data
    def raise_for_status(self):
        return None
    def json(self):
        return self.data


class FakeHTTP:
    def __init__(self, token=None, identity=None):
        self.token = token or {"access_token": "access-secret", "id_token": "signed-id-token", "expires_in": 3600}
        self.identity = {"sub": "google-subject-123", "email": "user@example.test"} if identity is None else identity
        self.calls = []
    def post(self, url, **kwargs):
        self.calls.append(("post", url, kwargs))
        return FakeResponse(self.token)
    def get(self, url, **kwargs):
        self.calls.append(("get", url, kwargs))
        return FakeResponse(self.identity)


class OAuthProviderAdapterTests(unittest.TestCase):
    def make_adapter(self, http, mapper=None, provider="google", nonce="test-nonce"):
        mapper = mapper or (lambda name, subject, email: "denza-account-7")
        return OAuthProviderAdapter(
            provider, client_id="client", client_secret="secret",
            redirect_uri="https://app.example.test/oauth/callback",
            account_mapper=mapper, http_session=http,
            identity_verifier=(
                (lambda token, client: {"iss": "https://accounts.google.com", "aud": client,
                                        "exp": time.time() + 3600, "sub": "google-subject-123", "nonce": nonce})
                if provider == "google"
                else (lambda token, identity, client: {"is_valid": True, "app_id": client,
                                                       "user_id": identity.get("id"), "expires_at": time.time() + 3600})
            ),
        )

    def test_google_exchange_fetches_verified_identity_then_maps_account(self):
        http = FakeHTTP()
        mapped = []
        adapter = self.make_adapter(http, lambda *args: mapped.append(args) or "denza-account-7")
        result = adapter.exchange_and_resolve_account("auth-code", "v" * 50, "test-nonce")
        self.assertEqual(result, "denza-account-7")
        self.assertEqual(mapped, [("google", "google-subject-123", "user@example.test")])
        self.assertEqual(len(http.calls), 2)
        self.assertEqual(http.calls[1][2]["headers"]["Authorization"], "Bearer access-secret")

    def test_meta_uses_graph_identity_endpoint(self):
        http = FakeHTTP(identity={"id": "meta-user-99", "email": "meta@example.test"})
        adapter = self.make_adapter(http, provider="meta")
        self.assertEqual(adapter.exchange_and_resolve_account("code", "v" * 50, "test-nonce"), "denza-account-7")
        self.assertIn("graph.facebook.com", http.calls[1][1])

    def test_rejects_missing_subject_and_bad_expiry(self):
        for token, identity in (
            ({"access_token": "a", "expires_in": 0}, {"sub": "x"}),
            ({"access_token": "a", "expires_in": 60}, {}),
            ({"expires_in": 60}, {"sub": "x"}),
        ):
            with self.subTest(token=token, identity=identity):
                adapter = self.make_adapter(FakeHTTP(token=token, identity=identity))
                with self.assertRaises(OAuthProviderError):
                    adapter.exchange_and_resolve_account("code", "v" * 50, "test-nonce")

    def test_google_rejects_invalid_issuer_audience_expiry_and_subject(self):
        invalid_claims = [
            {"iss": "https://attacker.example", "aud": "client", "exp": time.time() + 3600, "sub": "google-subject-123", "nonce": "test-nonce"},
            {"iss": "https://accounts.google.com", "aud": "other-client", "exp": time.time() + 3600, "sub": "google-subject-123"},
            {"iss": "https://accounts.google.com", "aud": "client", "exp": time.time() - 1, "sub": "google-subject-123"},
            {"iss": "https://accounts.google.com", "aud": "client", "exp": time.time() + 3600, "sub": "attacker-subject", "nonce": "test-nonce"},
            {"iss": "https://accounts.google.com", "aud": ["client", "other"], "exp": time.time() + 3600, "sub": "google-subject-123", "nonce": "test-nonce"},
            {"iss": "https://accounts.google.com", "aud": "client", "azp": "other-client", "exp": time.time() + 3600, "sub": "google-subject-123", "nonce": "test-nonce"},
        ]
        for claims in invalid_claims:
            adapter = OAuthProviderAdapter(
                "google", client_id="client", client_secret="secret",
                redirect_uri="https://app.example.test/oauth/callback",
                account_mapper=lambda *args: "denza-account-7", http_session=FakeHTTP(),
                identity_verifier=lambda token, client, claims=claims: dict(claims, nonce="test-nonce"),
            )
            with self.assertRaises(OAuthProviderError):
                adapter.exchange_and_resolve_account("code", "v" * 50)

    def test_google_accepts_multiple_audiences_only_with_matching_azp(self):
        adapter = OAuthProviderAdapter(
            "google", client_id="client", client_secret="secret",
            redirect_uri="https://app.example.test/oauth/callback",
            account_mapper=lambda *args: "denza-account-7", http_session=FakeHTTP(),
            identity_verifier=lambda token, client: {
                "iss": "https://accounts.google.com", "aud": [client, "other-client"],
                "azp": client, "exp": time.time() + 3600,
                "sub": "google-subject-123", "nonce": "expected-nonce",
            },
        )
        self.assertEqual(adapter.exchange_and_resolve_account("code", "v" * 50, "expected-nonce"), "denza-account-7")

    def test_google_rejects_missing_or_mismatched_oidc_nonce(self):
        for expected_nonce, returned_nonce in ((None, "test-nonce"), ("expected", "wrong")):
            adapter = OAuthProviderAdapter(
                "google", client_id="client", client_secret="secret",
                redirect_uri="https://app.example.test/oauth/callback",
                account_mapper=lambda *args: "denza-account-7",
                http_session=FakeHTTP(),
                identity_verifier=lambda token, client, returned=returned_nonce: {
                    "iss": "https://accounts.google.com", "aud": client,
                    "exp": time.time() + 3600, "sub": "google-subject-123",
                    "nonce": returned,
                },
            )
            with self.assertRaises(OAuthProviderError):
                adapter.exchange_and_resolve_account("code", "v" * 50, expected_nonce)

    def test_meta_rejects_token_from_another_app_or_user(self):
        for token_info in (
            {"is_valid": True, "app_id": "other", "user_id": "meta-user-99", "expires_at": time.time() + 3600},
            {"is_valid": True, "app_id": "client", "user_id": "other-user", "expires_at": time.time() + 3600},
            {"is_valid": False, "app_id": "client", "user_id": "meta-user-99", "expires_at": time.time() + 3600},
        ):
            adapter = OAuthProviderAdapter(
                "meta", client_id="client", client_secret="secret",
                redirect_uri="https://app.example.test/oauth/callback",
                account_mapper=lambda *args: "denza-account-7", http_session=FakeHTTP(identity={"id": "meta-user-99"}),
                identity_verifier=lambda token, identity, client, info=token_info: info,
            )
            with self.assertRaises(OAuthProviderError):
                adapter.exchange_and_resolve_account("code", "v" * 50)

    def test_mapper_failure_fails_closed(self):
        adapter = self.make_adapter(FakeHTTP(), lambda *args: (_ for _ in ()).throw(ValueError()))
        with self.assertRaises(OAuthProviderError):
            adapter.exchange_and_resolve_account("code", "v" * 50)

    def test_provider_adapter_requires_explicit_persistent_account_link(self):
        with tempfile.TemporaryDirectory() as directory:
            links = OAuthAccountLinkRegistry(Path(directory) / "links.sqlite3")
            adapter = OAuthProviderAdapter(
                "google", client_id="client", client_secret="secret",
                redirect_uri="https://app.example.test/oauth/callback",
                account_mapper=links.mapper, http_session=FakeHTTP(),
                identity_verifier=lambda token, client: {
                    "iss": "https://accounts.google.com", "aud": client,
                    "exp": time.time() + 3600, "sub": "google-subject-123",
                    "nonce": "test-nonce",
                },
            )
            with self.assertRaises(OAuthProviderError):
                adapter.exchange_and_resolve_account("code", "v" * 50, "test-nonce")
            links.link("denza-account-7", "google", "google-subject-123", consented=True)
            self.assertEqual(
                adapter.exchange_and_resolve_account("code", "v" * 50, "test-nonce"),
                "denza-account-7",
            )
            with self.assertRaises(OAuthAccountLinkError):
                links.link("denza-account-8", "google", "google-subject-123", consented=True)

    def test_provider_adapter_composes_with_oauth_callback_and_session_registry(self):
        with tempfile.TemporaryDirectory() as directory:
            now = [1_800_000_000]
            root = Path(directory)
            states = OAuthStateRegistry(root / "state.sqlite3", clock=lambda: now[0])
            sessions = SessionRegistry(root / "sessions.sqlite3", clock=lambda: now[0])
            http = FakeHTTP()
            state, nonce = states.create_login("browser-A")
            adapter = self.make_adapter(http, nonce=nonce)
            issuer = OAuthCallbackSessionIssuer(
                states, sessions, adapter.exchange_and_resolve_account
            )
            issued = issuer.complete(
                code="provider-code", state=state, browser_session_id="browser-A",
                code_verifier="v" * 50, nonce=nonce,
            )
            self.assertEqual(issued.account_id, "denza-account-7")
            self.assertEqual(sessions.authenticate_token(issued.token), "denza-account-7")

    def test_invalid_code_and_verifier_rejected_before_network(self):
        http = FakeHTTP()
        adapter = self.make_adapter(http)
        for code, verifier in (("", "v" * 50), ("x", "short")):
            with self.subTest(code=code):
                with self.assertRaises(OAuthProviderError):
                    adapter.exchange_and_resolve_account(code, verifier, "test-nonce")
        self.assertEqual(http.calls, [])


if __name__ == "__main__":
    unittest.main()
