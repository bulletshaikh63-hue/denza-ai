import unittest

from denza.oauth_token_lifecycle import OAuthTokenLifecycleAdapter, OAuthTokenOperationError


class Response:
    def __init__(self, payload=None):
        self.payload = payload or {}
    def raise_for_status(self):
        return None
    def json(self):
        return self.payload


class HTTP:
    def __init__(self, payload=None):
        self.payload = payload or {"access_token": "new-access", "expires_in": 3600}
        self.calls = []
    def post(self, url, **kwargs):
        self.calls.append(("post", url, kwargs))
        return Response(self.payload)
    def get(self, url, **kwargs):
        self.calls.append(("get", url, kwargs))
        return Response(self.payload)
    def delete(self, url, **kwargs):
        self.calls.append(("delete", url, kwargs))
        return Response({"success": True})


class OAuthTokenLifecycleTests(unittest.TestCase):
    def make(self, provider, http):
        return OAuthTokenLifecycleAdapter(
            provider, client_id="client", client_secret="secret",
            http_session=http,
        )

    def test_google_refresh_preserves_refresh_token_when_not_rotated(self):
        http = HTTP()
        old = {"access_token": "old", "refresh_token": "refresh", "expires_at": "2020-01-01T00:00:00+00:00"}
        updated = self.make("google", http).refresh(old)
        self.assertEqual(updated["access_token"], "new-access")
        self.assertEqual(updated["refresh_token"], "refresh")
        self.assertTrue(updated["expires_at"])
        self.assertIn("oauth2.googleapis.com/token", http.calls[0][1])

    def test_refresh_rotation_is_applied(self):
        http = HTTP({"access_token": "new", "refresh_token": "rotated", "expires_in": 1800})
        old = {"access_token": "old", "refresh_token": "refresh", "expires_at": "2020-01-01T00:00:00+00:00"}
        self.assertEqual(self.make("google", http).refresh(old)["refresh_token"], "rotated")

    def test_meta_uses_long_lived_exchange_endpoint(self):
        http = HTTP()
        self.make("meta", http).refresh({"access_token": "old", "refresh_token": "long-lived", "expires_at": "2020-01-01T00:00:00+00:00"})
        self.assertEqual(http.calls[0][0], "get")
        self.assertIn("graph.facebook.com", http.calls[0][1])
        self.assertEqual(http.calls[0][2]["params"]["grant_type"], "fb_exchange_token")

    def test_refresh_rejects_missing_refresh_token_and_bad_expiry(self):
        with self.assertRaises(OAuthTokenOperationError):
            self.make("google", HTTP()).refresh({"access_token": "old"})
        with self.assertRaises(OAuthTokenOperationError):
            self.make("google", HTTP({"access_token": "new", "expires_in": 0})).refresh({"refresh_token": "r"})

    def test_google_and_meta_revocation_endpoints(self):
        for provider, expected in (("google", "oauth2.googleapis.com/revoke"), ("meta", "graph.facebook.com")):
            http = HTTP()
            self.assertTrue(self.make(provider, http).revoke("access-token"))
            self.assertIn(expected, http.calls[0][1])

    def test_provider_http_failure_fails_closed(self):
        class Broken(HTTP):
            def post(self, url, **kwargs):
                raise OSError("offline")
        with self.assertRaises(OAuthTokenOperationError):
            self.make("google", Broken()).refresh({"refresh_token": "r"})


if __name__ == "__main__":
    unittest.main()
