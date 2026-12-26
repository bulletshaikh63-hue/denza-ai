"""Regression tests for the authenticated private-media WSGI boundary."""
import io
import json
import tempfile
import unittest
from pathlib import Path

from denza.private_media_api import PrivateMediaAPI
from denza.media_storage import PrivateMediaStore
from denza.session_registry import SessionRegistry


class FakeStore:
    max_bytes = 1024

    def __init__(self):
        self.items = {}

    def put(self, account, data, **meta):
        media_id = "a" * 32
        record = {"id": media_id, "account_id": account,
                  "content_type": meta["content_type"], "size": len(data)}
        self.items[(account, media_id)] = (data, record)
        return record

    def put_file(self, account, source_path, **meta):
        with open(source_path, "rb") as handle:
            return self.put(account, handle.read(), **meta)

    def get(self, account, media_id):
        if (account, media_id) not in self.items:
            raise KeyError("not found")
        return self.items[(account, media_id)]

    def open_verified(self, account, media_id):
        data, metadata = self.get(account, media_id)
        return io.BytesIO(data), metadata

    def delete(self, account, media_id):
        return self.items.pop((account, media_id), None) is not None


class PrivateMediaAPITests(unittest.TestCase):
    def setUp(self):
        self.store = FakeStore()
        self.api = PrivateMediaAPI(
            store=self.store, authenticate=lambda environ: environ.get("account")
        )

    def call_api(self, method, path, account=None, body=b"", content_type="video/mp4",
                 content_length=None):
        response = {}
        environ = {
            "REQUEST_METHOD": method, "PATH_INFO": path,
            "CONTENT_LENGTH": str(len(body)) if content_length is None else content_length,
            "CONTENT_TYPE": content_type, "wsgi.input": io.BytesIO(body), "account": account,
        }
        chunks = self.api(
            environ, lambda status, headers: response.update(
                status=status, headers=dict(headers)
            )
        )
        return response["status"], b"".join(chunks), response["headers"]

    def test_private_media_api_uses_server_side_session_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            sessions = SessionRegistry(Path(directory) / "sessions.sqlite3")
            issued = sessions.issue("alice")
            api = PrivateMediaAPI(store=self.store, authenticate=sessions.authenticate_environ)
            response = {}
            environ = {
                "REQUEST_METHOD": "POST",
                "PATH_INFO": "/api/private-media",
                "CONTENT_LENGTH": "5",
                "CONTENT_TYPE": "video/mp4",
                "wsgi.input": io.BytesIO(b"video"),
                "HTTP_AUTHORIZATION": "Bearer " + issued.token,
                "account_id": "mallory",
            }
            body = b"".join(api(environ, lambda status, headers: response.update(status=status)))
            self.assertTrue(response["status"].startswith("201"))
            self.assertEqual(json.loads(body)["account_id"], "alice")

    def test_private_media_api_rejects_revoked_and_expired_sessions(self):
        with tempfile.TemporaryDirectory() as directory:
            now = [1_800_000_000]
            sessions = SessionRegistry(
                Path(directory) / "sessions.sqlite3", clock=lambda: now[0]
            )
            revoked = sessions.issue("alice")
            expired = sessions.issue("alice", ttl_seconds=2)
            self.assertTrue(sessions.revoke(revoked.token))
            now[0] += 2
            api = PrivateMediaAPI(store=self.store, authenticate=sessions.authenticate_environ)
            for token in (revoked.token, expired.token):
                with self.subTest(token_status="revoked_or_expired"):
                    response = {}
                    environ = {
                        "REQUEST_METHOD": "GET",
                        "PATH_INFO": "/api/private-media/" + "a" * 32,
                        "HTTP_AUTHORIZATION": "Bearer " + token,
                    }
                    body = b"".join(api(
                        environ,
                        lambda status, headers: response.update(status=status),
                    ))
                    self.assertTrue(response["status"].startswith("401"))
                    self.assertEqual(json.loads(body), {"error": "unauthorized"})

    def test_rejects_store_without_streaming_contract(self):
        class LegacyStore:
            max_bytes = 1024
            def put(self, *args, **kwargs):
                return {}
            def get(self, *args, **kwargs):
                return b"", {}
            def delete(self, *args, **kwargs):
                return True
        with self.assertRaises(TypeError):
            PrivateMediaAPI(store=LegacyStore(), authenticate=lambda environ: "alice")

    def test_requires_authenticated_account(self):
        status, _, _ = self.call_api("POST", "/api/private-media", body=b"video")
        self.assertTrue(status.startswith("401"))

    def test_upload_download_and_tenant_isolation(self):
        status, payload, _ = self.call_api(
            "POST", "/api/private-media", "alice", b"video"
        )
        self.assertTrue(status.startswith("201"))
        media_id = json.loads(payload)["id"]
        status, body, headers = self.call_api(
            "GET", "/api/private-media/" + media_id, "alice"
        )
        self.assertTrue(status.startswith("200"))
        self.assertEqual(body, b"video")
        self.assertEqual(headers["Cache-Control"], "private, no-store")
        status, _, _ = self.call_api(
            "GET", "/api/private-media/" + media_id, "bob"
        )
        self.assertTrue(status.startswith("404"))

    def test_streaming_api_round_trip_uses_real_private_vault(self):
        with tempfile.TemporaryDirectory() as directory:
            store = PrivateMediaStore(Path(directory) / "vault", max_bytes=2048)
            api = PrivateMediaAPI(store=store, authenticate=lambda environ: "alice")
            body = b"video-data-" * 80
            upload_response = {}
            upload_environ = {
                "REQUEST_METHOD": "POST", "PATH_INFO": "/api/private-media",
                "CONTENT_LENGTH": str(len(body)), "CONTENT_TYPE": "video/mp4",
                "HTTP_X_FILENAME": "sample.mp4", "wsgi.input": io.BytesIO(body),
            }
            created = b"".join(api(
                upload_environ,
                lambda status, headers: upload_response.update(status=status),
            ))
            self.assertTrue(upload_response["status"].startswith("201"))
            media_id = json.loads(created)["id"]

            download_response = {}
            downloaded = b"".join(api(
                {"REQUEST_METHOD": "GET", "PATH_INFO": "/api/private-media/" + media_id},
                lambda status, headers: download_response.update(status=status, headers=dict(headers)),
            ))
            self.assertTrue(download_response["status"].startswith("200"))
            self.assertEqual(downloaded, body)
            self.assertEqual(download_response["headers"]["Content-Length"], str(len(body)))

    def test_large_vault_download_yields_bounded_chunks(self):
        with tempfile.TemporaryDirectory() as directory:
            limit = 3 * 1024 * 1024
            store = PrivateMediaStore(Path(directory) / "vault", max_bytes=limit)
            api = PrivateMediaAPI(store=store, authenticate=lambda environ: "alice")
            body = (b"0123456789abcdef" * ((2 * 1024 * 1024 + 13) // 16 + 1))[:2 * 1024 * 1024 + 13]
            upload_response = {}
            created = b"".join(api(
                {
                    "REQUEST_METHOD": "POST", "PATH_INFO": "/api/private-media",
                    "CONTENT_LENGTH": str(len(body)), "CONTENT_TYPE": "video/mp4",
                    "wsgi.input": io.BytesIO(body),
                },
                lambda status, headers: upload_response.update(status=status),
            ))
            self.assertTrue(upload_response["status"].startswith("201"))
            media_id = json.loads(created)["id"]

            download_response = {}
            chunks = api(
                {"REQUEST_METHOD": "GET", "PATH_INFO": "/api/private-media/" + media_id},
                lambda status, headers: download_response.update(status=status),
            )
            self.assertTrue(download_response["status"].startswith("200"))
            received = bytearray()
            for chunk in chunks:
                self.assertLessEqual(len(chunk), 1024 * 1024)
                received.extend(chunk)
            self.assertEqual(bytes(received), body)

    def test_upload_reads_request_in_bounded_chunks(self):
        class TrackingStream(io.BytesIO):
            def __init__(self, value):
                super().__init__(value)
                self.read_sizes = []
            def read(self, size=-1):
                self.read_sizes.append(size)
                return super().read(size)

        body = b"x" * 900
        stream = TrackingStream(body)
        response = {}
        environ = {
            "REQUEST_METHOD": "POST",
            "PATH_INFO": "/api/private-media",
            "CONTENT_LENGTH": str(len(body)),
            "CONTENT_TYPE": "video/mp4",
            "wsgi.input": stream,
            "account": "alice",
        }
        payload = b"".join(self.api(
            environ, lambda status, headers: response.update(status=status)
        ))
        self.assertTrue(response["status"].startswith("201"))
        self.assertEqual(json.loads(payload)["size"], len(body))
        self.assertTrue(stream.read_sizes)
        self.assertTrue(all(0 < size <= 1024 * 1024 for size in stream.read_sizes))

    def test_rejects_oversized_upload(self):
        status, _, _ = self.call_api(
            "POST", "/api/private-media", "alice", b"x" * 1025
        )
        self.assertTrue(status.startswith("413"))

    def test_rejects_malformed_or_negative_content_length(self):
        for value in ("not-a-number", "-1"):
            with self.subTest(value=value):
                status, _, _ = self.call_api(
                    "POST", "/api/private-media", "alice", b"video",
                    content_length=value,
                )
                self.assertTrue(status.startswith("400"))

    def test_rejects_empty_upload(self):
        status, _, _ = self.call_api("POST", "/api/private-media", "alice")
        self.assertTrue(status.startswith("400"))

    def test_upload_limit_cannot_exceed_storage_limit(self):
        with self.assertRaises(ValueError):
            PrivateMediaAPI(
                store=self.store,
                authenticate=lambda environ: "alice",
                max_upload_bytes=2048,
            )

    def test_upload_limit_must_be_positive_integer(self):
        for value in (0, -1, True, 1.5):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    PrivateMediaAPI(
                        store=self.store,
                        authenticate=lambda environ: "alice",
                        max_upload_bytes=value,
                    )

    def test_head_and_delete(self):
        _, payload, _ = self.call_api(
            "POST", "/api/private-media", "alice", b"clip"
        )
        media_id = json.loads(payload)["id"]
        status, body, headers = self.call_api(
            "HEAD", "/api/private-media/" + media_id, "alice"
        )
        self.assertTrue(status.startswith("200"))
        self.assertEqual(body, b"")
        self.assertEqual(headers["Content-Length"], "4")
        status, _, _ = self.call_api(
            "DELETE", "/api/private-media/" + media_id, "alice"
        )
        self.assertTrue(status.startswith("200"))
        status, _, _ = self.call_api(
            "GET", "/api/private-media/" + media_id, "alice"
        )
        self.assertTrue(status.startswith("404"))


if __name__ == "__main__":
    unittest.main()
