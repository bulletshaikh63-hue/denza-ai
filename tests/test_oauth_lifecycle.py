import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza.oauth_lifecycle import (token_is_expired, refresh_if_needed, generate_oauth_state,\n                                   verify_oauth_state, create_pkce_pair, pkce_s256_challenge)


class OAuthLifecycleTests(unittest.TestCase):
    def test_expiry_detection_and_leeway(self):
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        self.assertTrue(token_is_expired("2026-01-01T00:01:00Z", now=now))
        self.assertFalse(token_is_expired("2026-01-01T01:00:00Z", now=now))

    def test_refresh_is_injected_and_secret_not_echoed(self):
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        result = refresh_if_needed({"access_token": "old", "expires_at": "2025-01-01T00:00:00Z"},
            lambda: {"access_token": "new-secret", "expires_at": "2026-02-01T00:00:00Z"}, now=now)
        self.assertEqual(result["status"], "refreshed")
        self.assertEqual(result["token_record"]["access_token"], "new-secret")
        self.assertNotIn("old", str(result))

    def test_refresh_preserves_existing_refresh_token_when_provider_omits_rotation(self):
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        old = {"access_token": "old", "refresh_token": "keep-me",
               "expires_at": "2025-01-01T00:00:00Z", "scope": "media"}
        result = refresh_if_needed(old,
            lambda: {"access_token": "new", "expires_at": "2026-02-01T00:00:00Z"}, now=now)
        self.assertEqual(result["status"], "refreshed")
        self.assertEqual(result["token_record"]["refresh_token"], "keep-me")
        self.assertEqual(result["token_record"]["scope"], "media")

    def test_refresh_rotation_replaces_old_refresh_token(self):
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        old = {"access_token": "old", "refresh_token": "old-refresh",
               "expires_at": "2025-01-01T00:00:00Z"}
        result = refresh_if_needed(old,
            lambda: {"access_token": "new", "refresh_token": "rotated",
                     "expires_at": "2026-02-01T00:00:00Z"}, now=now)
        self.assertEqual(result["token_record"]["refresh_token"], "rotated")

    def test_missing_refresh_requires_reauthorization(self):
        self.assertEqual(refresh_if_needed({}, lambda: {})["status"], "reauthorization_required")

    def test_invalid_token_records_and_refresh_responses_fail_closed(self):
        for record in (None, {"access_token": 12, "expires_at": "2025-01-01T00:00:00Z"}):
            with self.subTest(record=record):
                self.assertEqual(refresh_if_needed(record, lambda: {})["status"],
                                 "reauthorization_required")
        now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        expired = {"access_token": "old", "expires_at": "2025-01-01T00:00:00Z"}
        self.assertEqual(refresh_if_needed(expired, lambda: None, now=now)["reason"],
                         "refresh_response_invalid")
        self.assertEqual(refresh_if_needed(expired, lambda: {"access_token": ""},
                                           now=now)["reason"], "refresh_returned_no_token")

    def test_non_string_and_malformed_expiry_fail_closed(self):
        for value in (123, "not-a-date", None):
            with self.subTest(value=value):
                self.assertTrue(token_is_expired(value))


if __name__ == "__main__":
    unittest.main()
