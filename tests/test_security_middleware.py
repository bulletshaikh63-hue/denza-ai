import json
import unittest

from denza.security_middleware import SecurityMiddleware


class SecurityMiddlewareTests(unittest.TestCase):
    def app(self, environ, start_response):
        start_response("200 OK", [("Content-Type", "text/plain")])
        return [environ["denza.request_id"].encode("ascii")]

    def invoke(self, middleware, **updates):
        env = {
            "PATH_INFO": "/",
            "REQUEST_METHOD": "GET",
            "CONTENT_LENGTH": "",
            "wsgi.url_scheme": "https",
            "HTTP_HOST": "denza.example",
        }
        env.update(updates)
        captured = {}
        def start_response(status, headers, exc_info=None):
            captured["status"] = status
            captured["headers"] = dict(headers)
        body = b"".join(middleware(env, start_response))
        captured["body"] = body
        return captured, env

    def middleware(self, **kwargs):
        return SecurityMiddleware(
            self.app, allowed_hosts={"denza.example"},
            allowed_origins={"https://denza.example"}, **kwargs
        )

    def test_rejects_plain_http(self):
        response, _ = self.invoke(self.middleware(), **{"wsgi.url_scheme": "http"})
        self.assertEqual(response["status"], "400 Bad Request")
        self.assertEqual(json.loads(response["body"]), {"error": "https_required"})

    def test_rejects_unapproved_host(self):
        response, _ = self.invoke(self.middleware(), HTTP_HOST="attacker.example")
        self.assertEqual(response["status"], "400 Bad Request")

    def test_rejects_unapproved_origin(self):
        response, _ = self.invoke(self.middleware(), HTTP_ORIGIN="https://evil.example")
        self.assertEqual(response["status"], "403 Forbidden")

    def test_rejects_malformed_content_length(self):
        response, _ = self.invoke(self.middleware(), CONTENT_LENGTH="12x")
        self.assertEqual(response["status"], "400 Bad Request")

    def test_rejects_negative_content_length(self):
        response, _ = self.invoke(self.middleware(), CONTENT_LENGTH="-1")
        self.assertEqual(response["status"], "400 Bad Request")

    def test_rejects_oversized_body_before_app(self):
        response, _ = self.invoke(self.middleware(max_body_bytes=10), CONTENT_LENGTH="11")
        self.assertEqual(response["status"], "413 Payload Too Large")

    def test_requires_length_for_body_methods(self):
        for method in ("POST", "PUT", "PATCH"):
            with self.subTest(method=method):
                response, _ = self.invoke(self.middleware(), REQUEST_METHOD=method)
                self.assertEqual(response["status"], "411 Length Required")
                self.assertEqual(json.loads(response["body"]), {"error": "content_length_required"})

    def test_allows_zero_length_body_when_explicit(self):
        response, _ = self.invoke(
            self.middleware(), REQUEST_METHOD="POST", CONTENT_LENGTH="0"
        )
        self.assertEqual(response["status"], "200 OK")

    def test_overwrites_client_supplied_request_id(self):
        response, env = self.invoke(self.middleware(), HTTP_X_REQUEST_ID="spoofed")
        self.assertEqual(response["status"], "200 OK")
        self.assertNotEqual(env["denza.request_id"], "spoofed")
        self.assertEqual(response["headers"]["X-Request-ID"], env["denza.request_id"])

    def test_adds_standard_security_headers(self):
        response, _ = self.invoke(self.middleware())
        self.assertEqual(response["headers"]["X-Frame-Options"], "DENY")
        self.assertEqual(response["headers"]["X-Content-Type-Options"], "nosniff")
        self.assertIn("Referrer-Policy", response["headers"])
        self.assertIn("Permissions-Policy", response["headers"])

    def test_private_media_responses_are_not_cacheable(self):
        response, _ = self.invoke(self.middleware(), PATH_INFO="/api/private-media/abc")
        self.assertEqual(response["headers"]["Cache-Control"], "no-store")

    def test_non_private_response_does_not_force_private_cache_policy(self):
        response, _ = self.invoke(self.middleware(), PATH_INFO="/health/live")
        self.assertNotIn("Cache-Control", response["headers"])

    def test_invalid_limit_is_rejected_at_configuration_time(self):
        for value in (0, -1, True, 1.5):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    self.middleware(max_body_bytes=value)


if __name__ == "__main__":
    unittest.main()
