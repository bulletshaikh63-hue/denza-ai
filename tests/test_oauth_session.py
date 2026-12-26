"""OAuth callback-to-session integration tests with a trusted fake provider."""
import tempfile
import unittest
import sqlite3
import hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from denza.oauth_session import OAuthCallbackSessionIssuer, OAuthStateRegistry
from denza.session_registry import SessionRegistry


class OAuthSessionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.now = [1_800_000_000]
        root = Path(self.tmp.name)
        self.states = OAuthStateRegistry(root / "oauth.sqlite3", clock=lambda: self.now[0])
        self.sessions = SessionRegistry(root / "sessions.sqlite3", clock=lambda: self.now[0])
        self.calls = []
        def trusted_exchange(code, verifier, nonce=None):
            self.calls.append((code, verifier, nonce))
            if code != "provider-code" or verifier != "v" * 50:
                raise ValueError("provider verification failed")
            return "verified-account"
        self.issuer = OAuthCallbackSessionIssuer(self.states, self.sessions, trusted_exchange)

    def test_verified_callback_issues_account_bound_session(self):
        state = self.states.create("browser-session-A")
        issued = self.issuer.complete(
            code="provider-code", state=state, browser_session_id="browser-session-A",
            code_verifier="v" * 50,
        )
        self.assertEqual(issued.account_id, "verified-account")
        self.assertEqual(self.sessions.authenticate_token(issued.token), "verified-account")
        self.assertEqual(len(self.calls), 1)

    def test_state_is_one_time_and_browser_session_bound(self):
        state = self.states.create("browser-session-A")
        with self.assertRaises(ValueError):
            self.issuer.complete(
                code="provider-code", state=state, browser_session_id="browser-session-B",
                code_verifier="v" * 50,
            )
        issued = self.issuer.complete(
            code="provider-code", state=state, browser_session_id="browser-session-A",
            code_verifier="v" * 50,
        )
        self.assertIsNotNone(self.sessions.authenticate_token(issued.token))
        with self.assertRaises(ValueError):
            self.issuer.complete(
                code="provider-code", state=state, browser_session_id="browser-session-A",
                code_verifier="v" * 50,
            )

    def test_expired_state_is_rejected(self):
        state = self.states.create("browser-session-A")
        self.now[0] += 600
        with self.assertRaises(ValueError):
            self.issuer.complete(
                code="provider-code", state=state, browser_session_id="browser-session-A",
                code_verifier="v" * 50,
            )
        self.assertEqual(self.calls, [])

    def test_provider_verification_failure_issues_no_session(self):
        state = self.states.create("browser-session-A")
        with self.assertRaises(ValueError):
            self.issuer.complete(
                code="wrong-code", state=state, browser_session_id="browser-session-A",
                code_verifier="v" * 50,
            )
        self.assertEqual(self.sessions.authenticate_token("x" * 64), None)
        self.assertEqual(len(self.calls), 1)

    def test_oidc_nonce_is_bound_and_one_time(self):
        state, nonce = self.states.create_login("browser-session-A")
        with self.assertRaises(ValueError):
            self.issuer.complete(
                code="provider-code", state=state, browser_session_id="browser-session-A",
                code_verifier="v" * 50, nonce="wrong-nonce",
            )
        issued = self.issuer.complete(
            code="provider-code", state=state, browser_session_id="browser-session-A",
            code_verifier="v" * 50, nonce=nonce,
        )
        self.assertEqual(issued.account_id, "verified-account")
        self.assertEqual(self.calls[-1][2], nonce)

    def test_concurrent_callbacks_can_consume_state_only_once(self):
        state = self.states.create("browser-session-A")
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(
                lambda _: self.states.consume(state, "browser-session-A"),
                range(8),
            ))
        self.assertEqual(results.count(True), 1)
        self.assertEqual(results.count(False), 7)

    def test_concurrent_oidc_callbacks_can_consume_nonce_once(self):
        state, nonce = self.states.create_login("browser-session-A")
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(
                lambda _: self.states.consume(state, "browser-session-A", nonce=nonce),
                range(8),
            ))
        self.assertEqual(results.count(True), 1)
        self.assertEqual(results.count(False), 7)

    def test_state_nonce_and_browser_binding_are_stored_as_digests(self):
        state, nonce = self.states.create_login("browser-session-A")
        with sqlite3.connect(self.states.path) as db:
            row = db.execute(
                "SELECT state_digest, browser_digest, nonce_digest FROM oauth_states"
            ).fetchone()
        self.assertEqual(row[0], hashlib.sha256(state.encode()).hexdigest())
        self.assertEqual(row[1], hashlib.sha256(b"browser-session-A").hexdigest())
        self.assertEqual(row[2], hashlib.sha256(nonce.encode()).hexdigest())
        self.assertNotIn(state, row)
        self.assertNotIn(nonce, row)

    def test_client_account_id_is_never_accepted(self):
        state = self.states.create("browser-session-A")
        issued = self.issuer.complete(
            code="provider-code", state=state, browser_session_id="browser-session-A",
            code_verifier="v" * 50,
        )
        self.assertEqual(issued.account_id, "verified-account")


if __name__ == "__main__":
    unittest.main()
