import unittest
from unittest import mock

from denza.safe_fetch import UnsafeSourceURL, safe_get, validate_public_url


class FakeResponse:
    def __init__(self, status=200, body=b"ok", headers=None):
        self.status_code = status
        self.headers = headers or {}
        self.body = body
        self.closed = False
        self._content = None
        self._content_consumed = False

    def iter_content(self, chunk_size=65536):
        yield self.body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError("HTTP error")

    def close(self):
        self.closed = True

    @property
    def content(self):
        return self._content

    @property
    def text(self):
        return self._content.decode()


class FakeSession:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.responses.pop(0)


class SafeFetchTests(unittest.TestCase):
    @mock.patch("denza.safe_fetch.socket.getaddrinfo", return_value=[
        (None, None, None, None, ("93.184.216.34", 443))
    ])
    def test_accepts_public_https_host(self, _dns):
        self.assertEqual(validate_public_url("https://example.com/a?q=1#fragment"),
                         "https://example.com/a?q=1")

    def test_rejects_non_http_schemes_and_credentials(self):
        for url in ("file:///etc/passwd", "ftp://example.com/a",
                    "https://user:pass@example.com/"):
            with self.subTest(url=url), self.assertRaises(UnsafeSourceURL):
                validate_public_url(url)

    def test_rejects_loopback_and_private_ip_literals(self):
        for url in ("http://127.0.0.1/", "http://10.0.0.2/",
                    "http://[::1]/", "http://localhost/"):
            with self.subTest(url=url), self.assertRaises(UnsafeSourceURL):
                validate_public_url(url)

    @mock.patch("denza.safe_fetch.socket.getaddrinfo", return_value=[
        (None, None, None, None, ("93.184.216.34", 443)),
        (None, None, None, None, ("10.0.0.4", 443)),
    ])
    def test_rejects_mixed_public_and_private_dns(self, _dns):
        with self.assertRaises(UnsafeSourceURL):
            validate_public_url("https://mixed.example/")

    @mock.patch("denza.safe_fetch.socket.getaddrinfo", side_effect=OSError("no DNS"))
    def test_rejects_unresolvable_host(self, _dns):
        with self.assertRaises(UnsafeSourceURL):
            validate_public_url("https://missing.example/")

    @mock.patch("denza.safe_fetch.socket.getaddrinfo", return_value=[
        (None, None, None, None, ("93.184.216.34", 443))
    ])
    def test_safe_get_disables_automatic_redirects(self, _dns):
        session = FakeSession([FakeResponse()])
        response = safe_get(session, "https://example.com/")
        self.assertEqual(response.content, b"ok")
        self.assertFalse(session.calls[0][1]["allow_redirects"])
        self.assertTrue(session.calls[0][1]["stream"])

    @mock.patch("denza.safe_fetch.socket.getaddrinfo", return_value=[
        (None, None, None, None, ("93.184.216.34", 443))
    ])
    def test_revalidates_redirect_target(self, _dns):
        session = FakeSession([
            FakeResponse(302, headers={"Location": "http://127.0.0.1/private"}),
        ])
        with self.assertRaises(UnsafeSourceURL):
            safe_get(session, "https://example.com/")
        self.assertEqual(len(session.calls), 1)

    @mock.patch("denza.safe_fetch.socket.getaddrinfo", return_value=[
        (None, None, None, None, ("93.184.216.34", 443))
    ])
    def test_enforces_response_size_limit(self, _dns):
        session = FakeSession([FakeResponse(body=b"12345")])
        with self.assertRaises(UnsafeSourceURL):
            safe_get(session, "https://example.com/", max_bytes=4)

    def test_rejects_nonstandard_ports(self):
        for url in ("https://example.com:8443/", "https://example.com:80/",
                    "http://example.com:443/"):
            with self.subTest(url=url), self.assertRaises(UnsafeSourceURL):
                validate_public_url(url)

    def test_rejects_overlong_urls(self):
        with self.assertRaises(UnsafeSourceURL):
            validate_public_url("https://example.com/" + "a" * 4100)

    @mock.patch("denza.safe_fetch.socket.getaddrinfo", return_value=[
        (None, None, None, None, ("93.184.216.34", 443))
    ])
    def test_redirect_without_location_is_rejected(self, _dns):
        response = FakeResponse(302)
        with self.assertRaises(UnsafeSourceURL):
            safe_get(FakeSession([response]), "https://example.com/")
        self.assertTrue(response.closed)

    @mock.patch("denza.safe_fetch.socket.getaddrinfo", return_value=[
        (None, None, None, None, ("93.184.216.34", 443))
    ])
    def test_redirect_hop_limit_is_enforced(self, _dns):
        session = FakeSession([
            FakeResponse(302, headers={"Location": "/one"}),
            FakeResponse(302, headers={"Location": "/two"}),
        ])
        with self.assertRaises(UnsafeSourceURL):
            safe_get(session, "https://example.com/", max_redirects=1)
        self.assertEqual(len(session.calls), 2)

    @mock.patch("denza.safe_fetch.socket.getaddrinfo", return_value=[
        (None, None, None, None, ("93.184.216.34", 443))
    ])
    def test_timeout_is_forwarded_to_http_client(self, _dns):
        session = FakeSession([FakeResponse()])
        safe_get(session, "https://example.com/", timeout=7)
        self.assertEqual(session.calls[0][1]["timeout"], 7)

    @mock.patch("denza.safe_fetch.socket.getaddrinfo", return_value=[
        (None, None, None, None, ("93.184.216.34", 443))
    ])
    def test_follows_validated_public_redirect(self, _dns):
        session = FakeSession([
            FakeResponse(302, headers={"Location": "https://example.com/final"}),
            FakeResponse(body=b"final"),
        ])
        response = safe_get(session, "https://example.com/start")
        self.assertEqual(response.content, b"final")
        self.assertEqual(len(session.calls), 2)
        self.assertEqual(session.responses, [])

    @mock.patch("denza.safe_fetch.socket.getaddrinfo", return_value=[
        (None, None, None, None, ("93.184.216.34", 443))
    ])
    def test_http_error_closes_response(self, _dns):
        response = FakeResponse(503)
        with self.assertRaises(RuntimeError):
            safe_get(FakeSession([response]), "https://example.com/")
        self.assertTrue(response.closed)
