import json
import tempfile
import unittest

from denza.production_readiness import health_app, readiness_report


class ProductionReadinessTests(unittest.TestCase):
    def valid_env(self, storage):
        return {
            "DENZA_SESSION_SECRET": "x" * 48,
            "DENZA_PUBLIC_BASE_URL": "https://denza.example.com",
            "DENZA_MEDIA_STORAGE_ROOT": storage,
        }

    def test_ready_when_required_production_config_is_valid(self):
        with tempfile.TemporaryDirectory() as storage:
            report = readiness_report(self.valid_env(storage))
        self.assertEqual(report["status"], "ready")
        self.assertTrue(all(report["checks"].values()))

    def test_missing_or_short_session_secret_blocks_readiness(self):
        with tempfile.TemporaryDirectory() as storage:
            env = self.valid_env(storage)
            env["DENZA_SESSION_SECRET"] = "short"
            report = readiness_report(env)
        self.assertEqual(report["status"], "not_ready")
        self.assertFalse(report["checks"]["session_secret"])

    def test_non_https_public_origin_blocks_readiness(self):
        with tempfile.TemporaryDirectory() as storage:
            env = self.valid_env(storage)
            env["DENZA_PUBLIC_BASE_URL"] = "http://denza.example.com"
            report = readiness_report(env)
        self.assertFalse(report["checks"]["public_https_url"])

    def test_malformed_public_url_blocks_readiness_without_crashing(self):
        with tempfile.TemporaryDirectory() as storage:
            env = self.valid_env(storage)
            env["DENZA_PUBLIC_BASE_URL"] = "https://[malformed"
            report = readiness_report(env)
        self.assertFalse(report["checks"]["public_https_url"])
        self.assertEqual(report["status"], "not_ready")

    def test_public_url_rejects_credentials_and_unexpected_ports(self):
        with tempfile.TemporaryDirectory() as storage:
            for url in ("https://user:pass@denza.example.com",
                        "https://denza.example.com:8443"):
                with self.subTest(url=url):
                    env = self.valid_env(storage)
                    env["DENZA_PUBLIC_BASE_URL"] = url
                    report = readiness_report(env)
                    self.assertFalse(report["checks"]["public_https_url"])

    def test_missing_storage_directory_blocks_readiness(self):
        report = readiness_report({
            "DENZA_SESSION_SECRET": "x" * 48,
            "DENZA_PUBLIC_BASE_URL": "https://denza.example.com",
            "DENZA_MEDIA_STORAGE_ROOT": "/path/that/does/not/exist",
        })
        self.assertFalse(report["checks"]["media_storage_directory"])

    def invoke(self, path):
        captured = {}
        def start_response(status, headers):
            captured["status"] = status
            captured["headers"] = dict(headers)
        body = b"".join(health_app({"PATH_INFO": path}, start_response))
        return captured, json.loads(body)

    def test_liveness_is_independent_of_readiness_configuration(self):
        response, payload = self.invoke("/health/live")
        self.assertEqual(response["status"], "200 OK")
        self.assertEqual(payload, {"status": "alive"})
        self.assertEqual(response["headers"]["Cache-Control"], "no-store")

    def test_readiness_returns_service_unavailable_until_configured(self):
        response, payload = self.invoke("/health/ready")
        self.assertEqual(response["status"], "503 Service Unavailable")
        self.assertEqual(payload["status"], "not_ready")
        self.assertNotIn("DENZA_SESSION_SECRET", json.dumps(payload))

    def test_unknown_health_route_is_not_found(self):
        response, payload = self.invoke("/health/unknown")
        self.assertEqual(response["status"], "404 Not Found")
        self.assertEqual(payload, {"error": "not_found"})


if __name__ == "__main__":
    unittest.main()
