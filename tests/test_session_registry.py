"""Tests for hashed, expiring, revocable DENZA API sessions."""
import sqlite3
import tempfile
import unittest
from pathlib import Path

from denza.session_registry import SessionRegistry


class SessionRegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.now = 1_800_000_000
        self.registry = SessionRegistry(
            Path(self.temp.name) / "sessions.sqlite3", clock=lambda: self.now
        )

    def test_issue_authenticate_and_persist_only_token_digest(self):
        issued = self.registry.issue("account-1", ttl_seconds=90)
        self.assertEqual(self.registry.authenticate_token(issued.token), "account-1")
        with sqlite3.connect(self.registry.database_path) as db:
            stored = db.execute("SELECT token_digest FROM api_sessions").fetchone()[0]
        self.assertNotEqual(stored, issued.token)
        self.assertEqual(len(stored), 64)

    def test_expired_session_is_rejected(self):
        issued = self.registry.issue("account-1", ttl_seconds=10)
        self.now += 10
        self.assertIsNone(self.registry.authenticate_token(issued.token))

    def test_revocation_is_immediate_and_idempotent(self):
        issued = self.registry.issue("account-1")
        self.assertTrue(self.registry.revoke(issued.token))
        self.assertFalse(self.registry.revoke(issued.token))
        self.assertIsNone(self.registry.authenticate_token(issued.token))

    def test_account_is_derived_from_token_not_request_input(self):
        issued = self.registry.issue("account-1")
        environ = {
            "HTTP_AUTHORIZATION": "Bearer " + issued.token,
            "account_id": "account-2",
        }
        self.assertEqual(self.registry.authenticate_environ(environ), "account-1")

    def test_rejects_malformed_authorization_headers(self):
        for header in ("", "Basic abc", "Bearer", "Bearer a b", "Bearer\txyz"):
            with self.subTest(header=header):
                self.assertIsNone(self.registry.authenticate_environ(
                    {"HTTP_AUTHORIZATION": header}
                ))

    def test_unknown_and_tampered_tokens_are_rejected(self):
        issued = self.registry.issue("account-1")
        altered = issued.token[:-1] + ("A" if issued.token[-1] != "A" else "B")
        self.assertIsNone(self.registry.authenticate_token(altered))
        self.assertIsNone(self.registry.authenticate_token("x" * 48))

    def test_ttl_and_account_validation(self):
        for ttl in (0, -1, True, 1.5, 30 * 24 * 3600 + 1):
            with self.subTest(ttl=ttl), self.assertRaises(ValueError):
                self.registry.issue("account-1", ttl_seconds=ttl)
        for account in ("../escape", "x", "", "bad/account"):
            with self.subTest(account=account), self.assertRaises(ValueError):
                self.registry.issue(account)

    def test_purge_expired_and_revoked_sessions(self):
        expired = self.registry.issue("account-1", ttl_seconds=5)
        revoked = self.registry.issue("account-2")
        self.registry.revoke(revoked.token)
        self.now += 5
        self.assertEqual(self.registry.purge_expired(), 2)
        self.assertIsNone(self.registry.authenticate_token(expired.token))


if __name__ == "__main__":
    unittest.main()
