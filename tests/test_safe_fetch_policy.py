import unittest
from unittest import mock

from denza.safe_fetch import UnsafeSourceURL, safe_get, validate_public_url


class Response:
    def __init__(self, status=200, body=b"ok", headers=None):
        self.status_code = status
        self.body = body
        self.headers = headers or {}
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


class Session:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.response


class SafeFetchPolicyTests(unittest.TestCase):
    @mock.patch("denza.safe_fetch.socket.getaddrinfo", return_value=[
        (None, None, None, None, ("93.184.216.34", 443))
    ])
    def test_host_allowlist_accepts_exact_domain_and_subdomain(self, _dns):
        self.assertEqual(
            validate_public_url("https://news.example.com/feed", allowed_hosts=["example.com"]),
            "https://news.example.com/feed",
        )

    @mock.patch("denza.safe_fetch.socket.getaddrinfo", return_value=[
        (None, None, None, None, ("93.184.216.34", 443))
    ])
    def test_host_allowlist_rejects_suffix_confusion(self, _dns):
        with self.assertRaises(UnsafeSourceURL):
            validate_public_url("https://example.com.evil.test/", allowed_hosts=["example.com"])

    def test_rejects_control_characters_and_backslashes(self):
        for url in ("https://example.com/\r\nHost:evil", "https://example.com\\@evil.test/"):
            with self.subTest(url=url), self.assertRaises(UnsafeSourceURL):
                validate_public_url(url)

    @mock.patch("denza.safe_fetch.socket.getaddrinfo", return_value=[
        (None, None, None, None, ("93.184.216.34", 443))
    ])
    def test_declared_oversized_content_length_is_rejected_before_streaming(self, _dns):
        response = Response(headers={"Content-Length": "999"})
        with self.assertRaises(UnsafeSourceURL):
            safe_get(Session(response), "https://example.com/", max_bytes=10)
        self.assertTrue(response.closed)

    @mock.patch("denza.safe_fetch.socket.getaddrinfo", return_value=[
        (None, None, None, None, ("93.184.216.34", 443))
    ])
    def test_malformed_content_length_is_rejected(self, _dns):
        response = Response(headers={"Content-Length": "not-a-number"})
        with self.assertRaises(UnsafeSourceURL):
            safe_get(Session(response), "https://example.com/")
        self.assertTrue(response.closed)

    @mock.patch("denza.safe_fetch.socket.getaddrinfo", return_value=[
        (None, None, None, None, ("93.184.216.34", 443))
    ])
    def test_content_type_allowlist_accepts_rss_xml(self, _dns):
        response = Response(headers={"Content-Type": "application/rss+xml; charset=utf-8"})
        result = safe_get(Session(response), "https://example.com/feed",
                          allowed_content_types=["application/rss+xml"])
        self.assertEqual(result.content, b"ok")

    @mock.patch("denza.safe_fetch.socket.getaddrinfo", return_value=[
        (None, None, None, None, ("93.184.216.34", 443))
    ])
    def test_content_type_allowlist_rejects_binary_payload(self, _dns):
        response = Response(headers={"Content-Type": "application/octet-stream"})
        with self.assertRaises(UnsafeSourceURL):
            safe_get(Session(response), "https://example.com/feed",
                     allowed_content_types=["application/rss+xml"])
        self.assertTrue(response.closed)

    def test_invalid_fetch_limits_fail_before_network_call(self):
        session = Session(Response())
        for kwargs in ({"timeout": 0}, {"max_bytes": 0}, {"max_redirects": -1},
                       {"max_redirects": 11}, {"max_bytes": True}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                safe_get(session, "https://example.com/", **kwargs)
        self.assertEqual(session.calls, [])

    @mock.patch("denza.safe_fetch.socket.getaddrinfo", return_value=[
        (None, None, None, None, ("93.184.216.34", 443))
    ])
    def test_http_requests_use_identity_encoding(self, _dns):
        session = Session(Response())
        safe_get(session, "https://example.com/")
        self.assertEqual(session.calls[0][1]["headers"]["Accept-Encoding"], "identity")


if __name__ == "__main__":
    unittest.main()
