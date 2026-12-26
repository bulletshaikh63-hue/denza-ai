"""One-time OAuth callback state and verified-identity session issuance.

Provider token exchange and identity verification are injected by the host.
This module never treats a client-supplied account ID as an identity claim.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Callable

from .session_registry import IssuedSession, SessionRegistry


class OAuthStateRegistry:
    """Single-host, one-time OAuth CSRF state bound to a browser session."""

    def __init__(self, database_path: str | Path, *, clock=None, ttl_seconds: int = 600):
        if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, int) or not 30 <= ttl_seconds <= 1800:
            raise ValueError("OAuth state TTL must be between 30 and 1800 seconds")
        self.path = Path(database_path).expanduser().resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            self.path.parent.chmod(0o700)
        except OSError:
            pass
        self.clock = clock or time.time
        self.ttl_seconds = ttl_seconds
        with self._connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS oauth_states (
                state_digest TEXT PRIMARY KEY,
                browser_digest TEXT NOT NULL,
                expires_at INTEGER NOT NULL,
                nonce_digest TEXT
            )""")
            columns = {row[1] for row in db.execute("PRAGMA table_info(oauth_states)")}
            if "nonce_digest" not in columns:
                db.execute("ALTER TABLE oauth_states ADD COLUMN nonce_digest TEXT")
            db.execute("CREATE INDEX IF NOT EXISTS idx_oauth_states_expiry ON oauth_states(expires_at)")
        try:
            self.path.chmod(0o600)
        except OSError:
            pass

    @contextmanager
    def _connection(self):
        db = sqlite3.connect(self.path, timeout=10)
        try:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("PRAGMA synchronous=FULL")
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()
            for suffix in ("", "-wal", "-shm"):
                sidecar = Path(str(self.path) + suffix)
                if sidecar.exists():
                    try:
                        sidecar.chmod(0o600)
                    except OSError:
                        pass

    @staticmethod
    def _hash(value: str) -> str:
        if not isinstance(value, str) or not value or len(value) > 512:
            raise ValueError("invalid OAuth binding value")
        return hashlib.sha256(value.encode("utf-8")).hexdigest()

    def create_login(self, browser_session_id: str) -> tuple[str, str]:
        """Create a state/nonce pair; only digests of both values are persisted."""
        browser_digest = self._hash(browser_session_id)
        state = secrets.token_urlsafe(32)
        nonce = secrets.token_urlsafe(32)
        now = int(self.clock())
        with self._connection() as db:
            db.execute("DELETE FROM oauth_states WHERE expires_at <= ?", (now,))
            db.execute(
                "INSERT INTO oauth_states(state_digest, browser_digest, expires_at, nonce_digest) VALUES (?, ?, ?, ?)",
                (self._hash(state), browser_digest, now + self.ttl_seconds, self._hash(nonce)),
            )
        return state, nonce

    def create(self, browser_session_id: str) -> str:
        """Create state-only transaction for OAuth providers without OIDC nonce."""
        browser_digest = self._hash(browser_session_id)
        state = secrets.token_urlsafe(32)
        now = int(self.clock())
        with self._connection() as db:
            db.execute("DELETE FROM oauth_states WHERE expires_at <= ?", (now,))
            db.execute(
                "INSERT INTO oauth_states(state_digest, browser_digest, expires_at, nonce_digest) VALUES (?, ?, ?, NULL)",
                (self._hash(state), browser_digest, now + self.ttl_seconds),
            )
        return state

    def consume(self, state: str, browser_session_id: str, *, nonce: str | None = None) -> bool:
        try:
            state_digest = self._hash(state)
            browser_digest = self._hash(browser_session_id)
            nonce_digest = self._hash(nonce) if nonce is not None else None
        except (TypeError, ValueError, UnicodeError):
            return False
        now = int(self.clock())
        with self._connection() as db:
            # Acquire the SQLite write reservation before reading so concurrent
            # callbacks cannot both observe and consume the same one-time state.
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT browser_digest, expires_at, nonce_digest FROM oauth_states WHERE state_digest = ?",
                (state_digest,),
            ).fetchone()
            if not row or row[1] <= now or not hmac.compare_digest(row[0], browser_digest):
                return False
            expected_nonce = row[2]
            if expected_nonce is not None and (
                nonce_digest is None or not hmac.compare_digest(expected_nonce, nonce_digest)
            ):
                return False
            if expected_nonce is None and nonce is not None:
                return False
            db.execute("DELETE FROM oauth_states WHERE state_digest = ?", (state_digest,))
            return True


class OAuthCallbackSessionIssuer:
    """Issue API sessions only after injected provider identity verification.

    exchange_and_resolve_account must exchange the authorization code with the
    provider, validate the provider response, and map its stable subject to a
    DENZA account. It must raise on any failure.
    """

    def __init__(
        self,
        states: OAuthStateRegistry,
        sessions: SessionRegistry,
        exchange_and_resolve_account: Callable[[str, str, str | None], str],
    ):
        if not callable(exchange_and_resolve_account):
            raise TypeError("trusted provider identity verifier is required")
        self.states = states
        self.sessions = sessions
        self.exchange_and_resolve_account = exchange_and_resolve_account

    def complete(
        self, *, code: str, state: str, browser_session_id: str,
        code_verifier: str, nonce: str | None = None, session_ttl_seconds: int = 3600,
    ) -> IssuedSession:
        if not isinstance(code, str) or not code or len(code) > 4096:
            raise ValueError("invalid OAuth authorization code")
        if not isinstance(code_verifier, str) or not 43 <= len(code_verifier) <= 128:
            raise ValueError("invalid PKCE verifier")
        if not self.states.consume(state, browser_session_id, nonce=nonce):
            raise ValueError("OAuth state invalid, expired, or already used")
        account_id = self.exchange_and_resolve_account(code, code_verifier, nonce)
        if not isinstance(account_id, str) or not account_id:
            raise ValueError("provider identity could not be mapped to an account")
        return self.sessions.issue(account_id, ttl_seconds=session_ttl_seconds)
