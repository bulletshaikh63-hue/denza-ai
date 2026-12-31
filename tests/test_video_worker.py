import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from denza.video_worker import VideoDownloadError, download_release_video


class VideoWorkerTests(unittest.TestCase):
    def test_rejects_untrusted_url_and_path(self):
        bad = [
            "http://github.com/a/b/releases/download/v1/a.mp4",
            "https://example.com/releases/download/v1/a.mp4",
            "https://github.com/a/b/archive/main.zip",
        ]
        for url in bad:
            with self.subTest(url=url), self.assertRaises(VideoDownloadError):
                download_release_video(url, "/tmp/denza-invalid.mp4")

    @patch("denza.video_worker.requests.get")
    def test_streams_release_asset(self, get):
        response = MagicMock()
        response.url = "https://release-assets.githubusercontent.com/file"
        response.headers = {"Content-Length": "4"}
        response.iter_content.return_value = [b"test"]
        response.__enter__.return_value = response
        get.return_value = response
        with TemporaryDirectory() as tmp:
            result = download_release_video(
                "https://github.com/acme/demo/releases/download/v1/input.mp4",
                Path(tmp) / "input.mp4",
            )
            self.assertEqual(result.read_bytes(), b"test")

    @patch("denza.video_worker.requests.get")
    def test_rejects_untrusted_redirect(self, get):
        response = MagicMock()
        response.url = "https://attacker.example/file"
        response.__enter__.return_value = response
        get.return_value = response
        with TemporaryDirectory() as tmp:
            with self.assertRaises(VideoDownloadError):
                download_release_video(
                    "https://github.com/acme/demo/releases/download/v1/input.mp4",
                    Path(tmp) / "input.mp4",
                )


if __name__ == "__main__":
    unittest.main()
