import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza.media_api import create_private_media_app
from denza.media_store import store_job_media


class PrivateMediaAPITests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        source = self.root / "source.mp4"
        source.write_bytes(b"0123456789")
        store_job_media(source, self.root / "vault", "job_1")
        self.app = create_private_media_app(
            authenticate=lambda env: env.get("test.account"),
            authorize=lambda account, job: account == "owner" and job == "job_1",
            vault_root=self.root / "vault",
        )

    def tearDown(self):
        self.tmp.cleanup()

    def request(self, method="GET", path="/api/media/job_1", account="owner", range_header=""):
        environ = {
            "REQUEST_METHOD": method,
            "PATH_INFO": path,
            "test.account": account,
            "HTTP_RANGE": range_header,
        }
        captured = {}
        def start_response(status, headers):
            captured["status"] = status
            captured["headers"] = dict(headers)
        body = self.app(environ, start_response)
        payload = b"".join(body)
        close = getattr(body, "close", None)
        if close:
            close()
        return captured, payload

    def test_authenticated_get_streams_private_video(self):
        response, body = self.request()
        self.assertEqual(response["status"], "200 OK")
        self.assertEqual(body, b"0123456789")
        self.assertEqual(response["headers"]["Cache-Control"], "private, no-store")
        self.assertEqual(response["headers"]["X-Content-Type-Options"], "nosniff")

    def test_missing_identity_is_unauthorized(self):
        response, body = self.request(account=None)
        self.assertEqual(response["status"], "401 Unauthorized")
        self.assertEqual(body, b"")

    def test_other_account_is_hidden_as_not_found(self):
        response, body = self.request(account="intruder")
        self.assertEqual(response["status"], "404 Not Found")
        self.assertEqual(body, b"")

    def test_supports_video_byte_ranges(self):
        response, body = self.request(range_header="bytes=2-5")
        self.assertEqual(response["status"], "206 Partial Content")
        self.assertEqual(body, b"2345")
        self.assertEqual(response["headers"]["Content-Range"], "bytes 2-5/10")

    def test_supports_suffix_range(self):
        response, body = self.request(range_header="bytes=-3")
        self.assertEqual(body, b"789")

    def test_rejects_unsatisfiable_range(self):
        response, body = self.request(range_header="bytes=20-30")
        self.assertEqual(response["status"], "416 Range Not Satisfiable")
        self.assertEqual(response["headers"]["Content-Range"], "bytes */10")

    def test_head_returns_headers_without_body(self):
        response, body = self.request(method="HEAD")
        self.assertEqual(response["status"], "200 OK")
        self.assertEqual(response["headers"]["Content-Length"], "10")
        self.assertEqual(body, b"")

    def test_rejects_other_methods_and_invalid_paths(self):
        response, _ = self.request(method="POST")
        self.assertEqual(response["status"], "405 Method Not Allowed")
        response, _ = self.request(path="/api/media/job_1/extra")
        self.assertEqual(response["status"], "404 Not Found")


if __name__ == "__main__":
    unittest.main()
