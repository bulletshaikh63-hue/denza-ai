import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza.reference_url import validate_reference_video_url


class ReferenceUrlTests(unittest.TestCase):
    def test_accepts_supported_public_video_urls(self):
        cases = [
            "https://www.instagram.com/reel/ABC123/",
            "https://www.youtube.com/shorts/abcdef12345",
            "https://youtu.be/abcdef12345",
            "https://www.youtube.com/watch?v=abcdef12345",
        ]
        for value in cases:
            with self.subTest(value=value):
                self.assertEqual(validate_reference_video_url(value), value)

    def test_watch_url_keeps_only_one_valid_video_id(self):
        self.assertEqual(
            validate_reference_video_url(
                "https://www.youtube.com/watch?feature=share&v=abcdef12345&utm_source=test"
            ),
            "https://www.youtube.com/watch?v=abcdef12345",
        )

    def test_rejects_watch_urls_without_one_valid_video_id(self):
        cases = [
            "https://youtube.com/watch",
            "https://youtube.com/watch?v=",
            "https://youtube.com/watch?v=short",
            "https://youtube.com/watch?v=abcdef12345&v=ghijkl67890",
            "https://youtube.com/watch?v=abcdef12345&broken",
        ]
        for value in cases:
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_reference_video_url(value)

    def test_strips_tracking_query_from_non_watch_urls(self):
        self.assertEqual(
            validate_reference_video_url(
                "https://www.instagram.com/reel/ABC123/?igsh=tracking"
            ),
            "https://www.instagram.com/reel/ABC123/",
        )

    def test_rejects_control_characters_before_url_parsing(self):
        for value in [
            "https://www.youtube.com/shorts/abc\ndef12345",
            "https://www.youtube.com/watch?v=abcdef12345\t&x=1",
            "https://www.instagram.com/reel/ABC123/\x7f",
        ]:
            with self.subTest(value=repr(value)), self.assertRaises(ValueError):
                validate_reference_video_url(value)

    def test_rejects_non_https_and_untrusted_hosts(self):
        for value in [
            "http://www.instagram.com/reel/ABC123/",
            "https://evil.example/reel/ABC123",
            "https://instagram.com.evil.example/reel/ABC123",
            "https://127.0.0.1/reel/ABC123",
            "https://localhost/reel/ABC123",
        ]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_reference_video_url(value)

    def test_rejects_credentials_ports_and_unsupported_paths(self):
        for value in [
            "https://user:pass@instagram.com/reel/ABC123/",
            "https://instagram.com:8443/reel/ABC123/",
            "https://instagram.com/accounts/login/",
            "https://youtube.com/channel/UC123",
            "https://youtu.be/short",
        ]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_reference_video_url(value)

    def test_rejects_malformed_and_oversized_values(self):
        for value in ["", "not a url", "https://[broken", "https://" + "a" * 2050]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_reference_video_url(value)


if __name__ == "__main__":
    unittest.main()
