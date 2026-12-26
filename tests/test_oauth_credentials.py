import json
import hmac
import sqlite3
import tempfile
import unittest
from pathlib import Path

from denza.oauth_credentials import OAuthCredentialError, OAuthCredentialStore


class OAuthCredentialStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "credentials.sqlite3"
        # Deterministic test-only byte transform; production must inject KMS.
        self.encrypt = lambda value, aad: bytes(byte ^ 0x5A for byte in value) + b'|' + aad
        def authenticated_test_decrypt(value, aad):
            encrypted, stored_aad = value.rsplit(b'|', 1)
            if not hmac.compare_digest(stored_aad, aad):
                raise ValueError("associated data mismatch")
            return bytes(byte ^ 0x5A for byte in encrypted)
        self.decrypt = authenticated_test_decrypt
        self.store = OAuthCredentialStore(
            self.path, encrypt=self.encrypt, decrypt=self.decrypt,
        )
        self.record = {
            "access_token": "access-secret",
            "refresh_token": "refresh-secret",
            "expires_at": "2030-01-01T00:00:00+00:00",
            "scopes": ["instagram_basic", "youtube.readonly"],
        }

    def test_persists_only_ciphertext_and_reopens(self):
        self.store.put("alice", "google", "subject-1", self.record)
        with sqlite3.connect(self.path) as db:
            raw = db.execute("SELECT ciphertext FROM oauth_credentials").fetchone()[0]
        self.assertNotIn(b"access-secret", raw)
        self.assertNotIn(b"refresh-secret", raw)
        reopened = OAuthCredentialStore(
            self.path, encrypt=self.encrypt, decrypt=self.decrypt
        )
        self.assertEqual(reopened.get("alice", "google", "subject-1"), self.record)

    def test_kms_receives_account_provider_subject_as_associated_data(self):
        seen = []
        def encrypt(value, aad):
            seen.append(aad)
            return self.encrypt(value, aad)
        store = OAuthCredentialStore(self.path, encrypt=encrypt, decrypt=self.decrypt)
        store.put("alice", "google", "subject-1", self.record)
        self.assertEqual(seen, [b'["alice","google","subject-1"]'])

    def test_account_provider_and_subject_are_isolated(self):
        self.store.put("alice", "google", "subject-1", self.record)
        self.assertIsNone(self.store.get("bob", "google", "subject-1"))
        self.assertIsNone(self.store.get("alice", "meta", "subject-1"))
        self.assertIsNone(self.store.get("alice", "google", "subject-2"))

    def test_ciphertext_cannot_be_moved_to_another_identity_context(self):
        self.store.put("alice", "google", "subject-1", self.record)
        with sqlite3.connect(self.path) as db:
            db.execute(
                "UPDATE oauth_credentials SET provider_subject=? WHERE account_id=? AND provider=?",
                ("subject-2", "alice", "google"),
            )
        with self.assertRaises(OAuthCredentialError):
            self.store.get("alice", "google", "subject-2")

    def test_upsert_supports_refresh_token_rotation(self):
        self.store.put("alice", "google", "subject-1", self.record)
        rotated = dict(self.record, access_token="new-access", refresh_token="new-refresh")
        self.store.put("alice", "google", "subject-1", rotated)
        self.assertEqual(self.store.get("alice", "google", "subject-1"), rotated)

    def test_revocation_is_immediate_and_idempotent(self):
        self.store.put("alice", "google", "subject-1", self.record)
        self.assertTrue(self.store.revoke("alice", "google", "subject-1"))
        self.assertIsNone(self.store.get("alice", "google", "subject-1"))
        self.assertFalse(self.store.revoke("alice", "google", "subject-1"))

    def test_delete_removes_revoked_credential(self):
        self.store.put("alice", "google", "subject-1", self.record)
        self.store.revoke("alice", "google", "subject-1")
        self.assertTrue(self.store.delete("alice", "google", "subject-1"))
        self.assertFalse(self.store.delete("alice", "google", "subject-1"))

    def test_rejects_invalid_records_and_identity(self):
        with self.assertRaises(OAuthCredentialError):
            self.store.put("alice", "google", "subject-1", {"access_token": "x"})
        with self.assertRaises(OAuthCredentialError):
            self.store.put("../alice", "google", "subject-1", self.record)
        with self.assertRaises(OAuthCredentialError):
            self.store.put("alice", "google", "subject-1", dict(self.record, expires_at="2030-01-01"))

    def test_kms_failures_fail_closed(self):
        failing = OAuthCredentialStore(
            Path(self.temp.name) / "failed.sqlite3",
            encrypt=lambda value, aad: (_ for _ in ()).throw(RuntimeError("kms down")),
            decrypt=lambda value, aad: value,
        )
        with self.assertRaises(OAuthCredentialError):
            failing.put("alice", "google", "subject-1", self.record)


if __name__ == "__main__":
    unittest.main()
