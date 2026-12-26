"""Persistent explicit links between DENZA accounts and provider identities.

Email addresses are deliberately not used to auto-link identities. Linking must
be initiated by an already-authenticated DENZA account with literal consent.
"""
from __future__ import annotations

import re
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path


class OAuthAccountLinkError(RuntimeError):
    pass


class OAuthAccountLinkRegistry:
    """Single-host SQLite provider identity map with uniqueness constraints."""

    _ACCOUNT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{1,47}$")
    _PROVIDERS = {"google", "meta"}

    def __init__(self, database_path: str | Path, *, clock=None):
        self.path = Path(database_path).expanduser().resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            self.path.parent.chmod(0o700)
        except OSError:
            pass
        self.clock = clock or time.time
        with self._connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS oauth_account_links (
                provider TEXT NOT NULL,
                provider_subject TEXT NOT NULL,
                account_id TEXT NOT NULL,
                linked_at INTEGER NOT NULL,
                PRIMARY KEY(provider, provider_subject),
                UNIQUE(provider, account_id)
            )""")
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

    @classmethod
    def _validate(cls, account_id: str, provider: str, provider_subject: str):
        if not isinstance(account_id, str) or not cls._ACCOUNT.fullmatch(account_id):
            raise ValueError("invalid DENZA account ID")
        if not isinstance(provider, str) or provider not in cls._PROVIDERS:
            raise ValueError("unsupported OAuth provider")
        if not isinstance(provider_subject, str) or not provider_subject.strip() or len(provider_subject) > 256:
            raise ValueError("invalid provider subject")
        if any(ord(ch) < 32 for ch in provider_subject):
            raise ValueError("provider subject contains control characters")
        return account_id, provider, provider_subject

    def link(self, account_id: str, provider: str, provider_subject: str,
             *, consented: bool) -> None:
        account, provider, subject = self._validate(account_id, provider, provider_subject)
        if consented is not True:
            raise OAuthAccountLinkError("explicit account-link consent is required")
        with self._connection() as db:
            # Serialize the read/check/insert sequence so concurrent link
            # requests cannot race past the uniqueness checks.
            db.execute("BEGIN IMMEDIATE")
            try:
                existing = db.execute(
                    "SELECT account_id FROM oauth_account_links WHERE provider = ? AND provider_subject = ?",
                    (provider, subject),
                ).fetchone()
                if existing:
                    if existing[0] == account:
                        return
                    raise OAuthAccountLinkError("provider identity is already linked to another DENZA account")
                account_link = db.execute(
                    "SELECT provider_subject FROM oauth_account_links WHERE provider = ? AND account_id = ?",
                    (provider, account),
                ).fetchone()
                if account_link:
                    raise OAuthAccountLinkError("DENZA account already has a linked identity for this provider")
                db.execute(
                    "INSERT INTO oauth_account_links(provider, provider_subject, account_id, linked_at) VALUES (?, ?, ?, ?)",
                    (provider, subject, account, int(self.clock())),
                )
            except sqlite3.IntegrityError as exc:
                raise OAuthAccountLinkError("provider identity link conflicts with an existing account link") from exc

    def resolve(self, provider: str, provider_subject: str, email: str | None = None) -> str:
        if not isinstance(provider, str) or provider not in self._PROVIDERS:
            raise ValueError("unsupported OAuth provider")
        if (not isinstance(provider_subject, str) or not provider_subject.strip()
                or len(provider_subject) > 256 or any(ord(ch) < 32 for ch in provider_subject)):
            raise ValueError("invalid provider subject")
        # Email is intentionally ignored: it is mutable and not a safe linking key.
        with self._connection() as db:
            row = db.execute(
                "SELECT account_id FROM oauth_account_links WHERE provider = ? AND provider_subject = ?",
                (provider, provider_subject),
            ).fetchone()
        if not row:
            raise OAuthAccountLinkError("provider identity is not linked; explicit linking required")
        return row[0]

    def mapper(self, provider: str, provider_subject: str, email: str | None = None) -> str:
        """Drop-in account_mapper callback for OAuthProviderAdapter."""
        return self.resolve(provider, provider_subject, email)

    def unlink(self, account_id: str, provider: str, provider_subject: str) -> bool:
        account, provider, subject = self._validate(account_id, provider, provider_subject)
        with self._connection() as db:
            cursor = db.execute(
                "DELETE FROM oauth_account_links WHERE account_id = ? AND provider = ? AND provider_subject = ?",
                (account, provider, subject),
            )
            return cursor.rowcount == 1
