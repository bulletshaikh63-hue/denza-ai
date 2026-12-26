import tempfile
import hmac
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from denza.oauth_credentials import OAuthCredentialStore
from denza.oauth_token_service import OAuthTokenService, OAuthTokenServiceError
from denza.session_registry import SessionRegistry


class Adapter:
    def __init__(self, provider="google", fail_revoke=False):
        self.provider = provider
        self.fail_revoke = fail_revoke
        self.refresh_calls = 0
        self.revoked = []
    def refresh(self, record):
        self.refresh_calls += 1
        return dict(record, access_token="fresh-access",
                    expires_at=(datetime.now(timezone.utc) + timedelta(hours=1)).isoformat())
    def revoke(self, token):
        if self.fail_revoke:
            raise RuntimeError("provider unavailable")
        self.revoked.append(token)
        return True


class OAuthTokenServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        transform = lambda value, aad: bytes(byte ^ 0x5A for byte in value) + b'|' + aad
        def untransform(value, aad):
            encrypted, stored_aad = value.rsplit(b'|', 1)
            if not hmac.compare_digest(stored_aad, aad):
                raise ValueError("associated data mismatch")
            return bytes(byte ^ 0x5A for byte in encrypted)
        self.store = OAuthCredentialStore(root / "credentials.db", encrypt=transform, decrypt=untransform)
        self.sessions = SessionRegistry(root / "sessions.db")
        self.adapter = Adapter()
        self.service = OAuthTokenService(self.store, self.sessions, {"google": self.adapter}, refresh_skew_seconds=60)
        self.expired = {
            "access_token": "old-access", "refresh_token": "refresh",
            "expires_at": (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat(),
            "scopes": ["openid"],
        }
        self.store.put("alice", "google", "sub-1", self.expired)

    def test_expired_token_refreshes_and_persists_rotated_record(self):
        token = self.service.get_valid_token("alice", "google", "sub-1")
        self.assertEqual(token["access_token"], "fresh-access")
        self.assertEqual(self.adapter.refresh_calls, 1)
        self.assertEqual(self.store.get("alice", "google", "sub-1"), token)

    def test_valid_token_does_not_refresh(self):
        valid = dict(self.expired, expires_at=(datetime.now(timezone.utc) + timedelta(hours=2)).isoformat())
        self.store.put("alice", "google", "sub-1", valid)
        self.assertEqual(self.service.get_valid_token("alice", "google", "sub-1"), valid)
        self.assertEqual(self.adapter.refresh_calls, 0)

    def test_account_isolation(self):
        with self.assertRaises(OAuthTokenServiceError):
            self.service.get_valid_token("mallory", "google", "sub-1")

    def test_disconnect_revokes_local_credential_and_all_account_sessions(self):
        issued = self.sessions.issue("alice")
        self.service.disconnect("alice", "google", "sub-1")
        self.assertIsNone(self.store.get("alice", "google", "sub-1"))
        self.assertIsNone(self.sessions.authenticate_token(issued.token))
        self.assertEqual(self.adapter.revoked, ["old-access"])

    def test_remote_revoke_failure_still_blocks_local_access(self):
        broken = Adapter(fail_revoke=True)
        service = OAuthTokenService(self.store, self.sessions, {"google": broken})
        issued = self.sessions.issue("alice")
        with self.assertRaisesRegex(OAuthTokenServiceError, "local credential and sessions revoked"):
            service.disconnect("alice", "google", "sub-1")
        self.assertIsNone(self.store.get("alice", "google", "sub-1"))
        self.assertIsNone(self.sessions.authenticate_token(issued.token))

    def test_kms_read_failure_still_revokes_local_session(self):
        issued = self.sessions.issue("alice")
        broken_store = OAuthCredentialStore(
            self.store.path,
            encrypt=lambda value, aad: value,
            decrypt=lambda value, aad: (_ for _ in ()).throw(RuntimeError("kms unavailable")),
        )
        service = OAuthTokenService(broken_store, self.sessions, {"google": self.adapter})
        with self.assertRaisesRegex(OAuthTokenServiceError, "local credential and sessions revoked"):
            service.disconnect("alice", "google", "sub-1")
        self.assertIsNone(self.sessions.authenticate_token(issued.token))
        self.assertIsNone(self.store.get("alice", "google", "sub-1"))

    def test_session_revocation_runs_even_if_credential_revoke_fails(self):
        issued = self.sessions.issue("alice")
        class BrokenRevokeStore:
            def __init__(self, delegate):
                self.delegate = delegate
            def get(self, *args):
                return self.delegate.get(*args)
            def revoke(self, *args):
                raise RuntimeError("database unavailable")
        service = OAuthTokenService(
            BrokenRevokeStore(self.store), self.sessions, {"google": self.adapter}
        )
        with self.assertRaisesRegex(OAuthTokenServiceError, "local invalidation store failed"):
            service.disconnect("alice", "google", "sub-1")
        self.assertIsNone(self.sessions.authenticate_token(issued.token))

    def test_missing_credential_requires_reconnect(self):
        with self.assertRaises(OAuthTokenServiceError):
            self.service.get_valid_token("bob", "google", "sub-1")


if __name__ == "__main__":
    unittest.main()
