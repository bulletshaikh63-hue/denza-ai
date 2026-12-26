import unittest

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
        self.token = token or {"access_token": "access-secret", "expires_in": 3600}
        self.identity = identity or {"sub": "google-subject-123", "email": "user@example.test"}
        self.calls = []
    def post(self, url, **kwargs):
        self.calls.append(("post", url, kwargs))
        return FakeResponse(self.token)
    def get(self, url, **kwargs):
        self.calls.append(("get", url, kwargs))
        return FakeResponse(self.identity)


class OAuthProviderAdapterTests(unittest.TestCase):
    def make_adapter(self, http, mapper=None, provider="google"):
        mapper = mapper or (lambda name, subject, email: "denza-account-7")
        return OAuthProviderAdapter(
            provider, client_id="client", client_secret="secret",
            redirect_uri="https://app.example.test/oauth/callback",
            account_mapper=mapper, http_session=http,
        )

    def test_google_exchange_fetches_verified_identity_then_maps_account(self):
        http = FakeHTTP()
        mapped = []
        adapter = self.make_adapter(http, lambda *args: mapped.append(args) or "denza-account-7")
        result = adapter.exchange_and_resolve_account("auth-code", "v" * 50)
        self.assertEqual(result, "denza-account-7")
        self.assertEqual(mapped, [("google", "google-subject-123", "user@example.test")])
        self.assertEqual(len(http.calls), 2)
        self.assertEqual(http.calls[1][2]["headers"]["Authorization"], "Bearer access-secret")

    def test_meta_uses_graph_identity_endpoint(self):
        http = FakeHTTP(identity={"id": "meta-user-99", "email": "meta@example.test"})
        adapter = self.make_adapter(http, provider="meta")
        self.assertEqual(adapter.exchange_and_resolve_account("code", "v" * 50), "denza-account-7")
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
                    adapter.exchange_and_resolve_account("code", "v" * 50)

    def test_mapper_failure_fails_closed(self):
        adapter = self.make_adapter(FakeHTTP(), lambda *args: (_ for _ in ()).throw(ValueError()))
        with self.assertRaises(OAuthProviderError):
            adapter.exchange_and_resolve_account("code", "v" * 50)

    def test_invalid_code_and_verifier_rejected_before_network(self):
        http = FakeHTTP()
        adapter = self.make_adapter(http)
        for code, verifier in (("", "v" * 50), ("x", "short")):
            with self.subTest(code=code):
                with self.assertRaises(OAuthProviderError):
                    adapter.exchange_and_resolve_account(code, verifier)
        self.assertEqual(http.calls, [])


if __name__ == "__main__":
    unittest.main()
