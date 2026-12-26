"""Encrypted-at-rest OAuth credential persistence using a host-managed KMS.

This module never implements cryptography. The host injects authenticated
encryption/decryption functions backed by a KMS or approved secret manager.
SQLite stores only opaque ciphertext and account/provider metadata.
"""
from __future__ import annotations

import json
import re
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Mapping


class OAuthCredentialError(RuntimeError):
    pass


_PROVIDER = re.compile(r"^[a-z][a-z0-9_-]{1,31}$")
_ACCOUNT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{1,47}$")
_SUBJECT = re.compile(r"^[A-Za-z0-9._:-]{1,256}$")


class OAuthCredentialStore:
    """Single-host index for KMS-encrypted provider token records.

    encrypt(plaintext: bytes, associated_data: bytes) -> ciphertext: bytes
    decrypt(ciphertext: bytes, associated_data: bytes) -> plaintext: bytes

    Associated data is the canonical account/provider/subject tuple and must
    be authenticated by the injected KMS/envelope-encryption adapter.
    """

    def __init__(self, database_path, *, encrypt: Callable[[bytes, bytes], bytes],
                 decrypt: Callable[[bytes, bytes], bytes]):
        if not callable(encrypt) or not callable(decrypt):
            raise TypeError("KMS encrypt and decrypt callbacks are required")
        self.path = Path(database_path)
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.encrypt = encrypt
        self.decrypt = decrypt
        self._initialize()

    @contextmanager
    def _connection(self):
        connection = sqlite3.connect(str(self.path), timeout=10)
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
            for suffix in ("", "-wal", "-shm"):
                sidecar = Path(str(self.path) + suffix)
                if sidecar.exists():
                    try:
                        sidecar.chmod(0o600)
                    except OSError:
                        pass

    def _initialize(self):
        with self._connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS oauth_credentials (
                account_id TEXT NOT NULL,
                provider TEXT NOT NULL,
                provider_subject TEXT NOT NULL,
                ciphertext BLOB NOT NULL,
                updated_at TEXT NOT NULL,
                revoked_at TEXT,
                PRIMARY KEY (account_id, provider, provider_subject)
            )""")
        try:
            self.path.chmod(0o600)
            self.path.parent.chmod(0o700)
        except OSError:
            pass

    @staticmethod
    def _identity(account_id, provider, subject):
        if not isinstance(account_id, str) or not _ACCOUNT.fullmatch(account_id):
            raise OAuthCredentialError("account ID invalid")
        if not isinstance(provider, str) or not _PROVIDER.fullmatch(provider):
            raise OAuthCredentialError("provider invalid")
        if not isinstance(subject, str) or not _SUBJECT.fullmatch(subject):
            raise OAuthCredentialError("provider subject invalid")

    @staticmethod
    def _validate_record(record):
        if not isinstance(record, Mapping):
            raise OAuthCredentialError("token record invalid")
        access = record.get("access_token")
        if not isinstance(access, str) or not access.strip() or len(access) > 16384:
            raise OAuthCredentialError("access token missing or invalid")
        refresh = record.get("refresh_token")
        if refresh is not None and (not isinstance(refresh, str) or not refresh or len(refresh) > 16384):
            raise OAuthCredentialError("refresh token invalid")
        expiry = record.get("expires_at")
        if not isinstance(expiry, str):
            raise OAuthCredentialError("token expiry required")
        try:
            parsed = datetime.fromisoformat(expiry.replace("Z", "+00:00"))
        except ValueError as exc:
            raise OAuthCredentialError("token expiry invalid") from exc
        if parsed.tzinfo is None:
            raise OAuthCredentialError("token expiry must include timezone")
        scopes = record.get("scopes", [])
        if not isinstance(scopes, list) or len(scopes) > 128 or any(not isinstance(s, str) or len(s) > 128 for s in scopes):
            raise OAuthCredentialError("token scopes invalid")
        try:
            encoded = json.dumps(dict(record), separators=(",", ":"), sort_keys=True).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise OAuthCredentialError("token record is not JSON serializable") from exc
        if len(encoded) > 65536:
            raise OAuthCredentialError("token record too large")
        return encoded

    @staticmethod
    def _associated_data(account_id: str, provider: str, provider_subject: str) -> bytes:
        return json.dumps(
            [account_id, provider, provider_subject], separators=(",", ":")
        ).encode("utf-8")

    def put(self, account_id: str, provider: str, provider_subject: str,
            token_record: Mapping) -> None:
        self._identity(account_id, provider, provider_subject)
        plaintext = self._validate_record(token_record)
        try:
            ciphertext = self.encrypt(plaintext, self._associated_data(account_id, provider, provider_subject))
        except Exception as exc:
            raise OAuthCredentialError("KMS encryption failed") from exc
        if not isinstance(ciphertext, bytes) or not ciphertext:
            raise OAuthCredentialError("KMS returned invalid ciphertext")
        now = datetime.now(timezone.utc).isoformat()
        with self._connection() as db:
            db.execute("""INSERT INTO oauth_credentials
                (account_id, provider, provider_subject, ciphertext, updated_at, revoked_at)
                VALUES (?, ?, ?, ?, ?, NULL)
                ON CONFLICT(account_id, provider, provider_subject) DO UPDATE SET
                ciphertext=excluded.ciphertext, updated_at=excluded.updated_at,
                revoked_at=NULL""",
                (account_id, provider, provider_subject, sqlite3.Binary(ciphertext), now))

    def get(self, account_id: str, provider: str, provider_subject: str):
        self._identity(account_id, provider, provider_subject)
        with self._connection() as db:
            row = db.execute("""SELECT ciphertext FROM oauth_credentials
                WHERE account_id=? AND provider=? AND provider_subject=? AND revoked_at IS NULL""",
                (account_id, provider, provider_subject)).fetchone()
        if row is None:
            return None
        try:
            plaintext = self.decrypt(bytes(row[0]), self._associated_data(account_id, provider, provider_subject))
            record = json.loads(plaintext.decode("utf-8"))
        except Exception as exc:
            raise OAuthCredentialError("KMS decryption or credential decoding failed") from exc
        self._validate_record(record)
        return record

    def revoke(self, account_id: str, provider: str, provider_subject: str) -> bool:
        self._identity(account_id, provider, provider_subject)
        now = datetime.now(timezone.utc).isoformat()
        with self._connection() as db:
            cursor = db.execute("""UPDATE oauth_credentials SET revoked_at=?
                WHERE account_id=? AND provider=? AND provider_subject=? AND revoked_at IS NULL""",
                (now, account_id, provider, provider_subject))
        return cursor.rowcount == 1

    def delete(self, account_id: str, provider: str, provider_subject: str) -> bool:
        self._identity(account_id, provider, provider_subject)
        with self._connection() as db:
            cursor = db.execute("""DELETE FROM oauth_credentials
                WHERE account_id=? AND provider=? AND provider_subject=?""",
                (account_id, provider, provider_subject))
        return cursor.rowcount == 1
