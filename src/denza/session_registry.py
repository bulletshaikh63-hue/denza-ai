"""Server-side bearer sessions for authenticated DENZA API boundaries.

Only SHA-256 token digests are persisted. Raw bearer tokens are returned once
at creation and must be delivered over HTTPS by the hosting application.
"""
from __future__ import annotations

import hashlib
import re
import secrets
import sqlite3
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

_ACCOUNT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{1,47}$")


@dataclass(frozen=True)
class IssuedSession:
    account_id: str
    token: str
    expires_at: int


class SessionRegistry:
    """Single-host SQLite session registry; not a distributed session service."""

    def __init__(self, database_path: str | Path, *, clock=None):
        self.database_path = Path(database_path).expanduser().resolve()
        self.database_path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            self.database_path.parent.chmod(0o700)
        except OSError:
            pass
        self.clock = clock or time.time
        with self._connection() as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS api_sessions (
                    token_digest TEXT PRIMARY KEY,
                    account_id TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL,
                    revoked_at INTEGER
                )"""
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_api_sessions_account "
                "ON api_sessions(account_id, expires_at)"
            )
        try:
            self.database_path.chmod(0o600)
        except OSError:
            pass

    @contextmanager
    def _connection(self):
        connection = sqlite3.connect(self.database_path, timeout=10)
        try:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute("PRAGMA synchronous=FULL")
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    @staticmethod
    def _account(account_id: str) -> str:
        if not isinstance(account_id, str) or not _ACCOUNT_ID.fullmatch(account_id):
            raise ValueError("invalid account id")
        return account_id

    @staticmethod
    def _digest(token: str) -> str:
        if not isinstance(token, str) or not (40 <= len(token) <= 128):
            raise ValueError("invalid session token")
        try:
            encoded = token.encode("ascii")
        except UnicodeEncodeError as exc:
            raise ValueError("invalid session token") from exc
        return hashlib.sha256(encoded).hexdigest()

    def issue(self, account_id: str, *, ttl_seconds: int = 3600) -> IssuedSession:
        account = self._account(account_id)
        if isinstance(ttl_seconds, bool) or not isinstance(ttl_seconds, int):
            raise ValueError("ttl_seconds must be a positive integer")
        if not 1 <= ttl_seconds <= 30 * 24 * 3600:
            raise ValueError("ttl_seconds is outside the allowed range")
        now = int(self.clock())
        token = secrets.token_urlsafe(48)
        digest = hashlib.sha256(token.encode("ascii")).hexdigest()
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO api_sessions "
                "(token_digest, account_id, created_at, expires_at, revoked_at) "
                "VALUES (?, ?, ?, ?, NULL)",
                (digest, account, now, now + ttl_seconds),
            )
        return IssuedSession(account, token, now + ttl_seconds)

    def authenticate_token(self, token: str) -> str | None:
        try:
            digest = self._digest(token)
        except ValueError:
            return None
        now = int(self.clock())
        with self._connection() as connection:
            row = connection.execute(
                "SELECT account_id FROM api_sessions "
                "WHERE token_digest = ? AND revoked_at IS NULL AND expires_at > ?",
                (digest, now),
            ).fetchone()
        return row[0] if row else None

    def authenticate_environ(self, environ: dict) -> str | None:
        """Authenticate only a strict Authorization: Bearer header."""
        header = environ.get("HTTP_AUTHORIZATION", "")
        if not isinstance(header, str):
            return None
        scheme, separator, token = header.partition(" ")
        if not separator or scheme.lower() != "bearer" or not token or " " in token:
            return None
        return self.authenticate_token(token)

    def revoke(self, token: str) -> bool:
        try:
            digest = self._digest(token)
        except ValueError:
            return False
        now = int(self.clock())
        with self._connection() as connection:
            cursor = connection.execute(
                "UPDATE api_sessions SET revoked_at = ? "
                "WHERE token_digest = ? AND revoked_at IS NULL",
                (now, digest),
            )
            return cursor.rowcount == 1

    def revoke_account(self, account_id: str) -> int:
        """Revoke every active API session belonging to one DENZA account."""
        account = self._account(account_id)
        now = int(self.clock())
        with self._connection() as connection:
            cursor = connection.execute(
                "UPDATE api_sessions SET revoked_at = ? "
                "WHERE account_id = ? AND revoked_at IS NULL",
                (now, account),
            )
            return cursor.rowcount

    def purge_expired(self) -> int:
        now = int(self.clock())
        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM api_sessions WHERE expires_at <= ? OR revoked_at IS NOT NULL",
                (now,),
            )
            return cursor.rowcount
