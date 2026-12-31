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
    def test_streams_release_asset_only_after_trusted_redirect(self, get):
        redirect = MagicMock()
        redirect.status_code = 302
        redirect.headers = {"Location": "https://release-assets.githubusercontent.com/file"}
        redirect.__enter__.return_value = redirect
        response = MagicMock()
        response.status_code = 200
        response.url = "https://release-assets.githubusercontent.com/file"
        response.headers = {"Content-Length": "4"}
        response.iter_content.return_value = [b"test"]
        response.__enter__.return_value = response
        get.side_effect = [redirect, response]
        with TemporaryDirectory() as tmp:
            result = download_release_video(
                "https://github.com/acme/demo/releases/download/v1/input.mp4",
                Path(tmp) / "input.mp4",
            )
            self.assertEqual(result.read_bytes(), b"test")
            self.assertEqual(get.call_count, 2)
            self.assertFalse(get.call_args.kwargs["allow_redirects"])

    @patch("denza.video_worker.requests.get")
    def test_private_draft_asset_token_is_sent_only_to_github_redirector(self, get):
        redirect = MagicMock()
        redirect.status_code = 302
        redirect.headers = {"Location": "https://release-assets.githubusercontent.com/file"}
        redirect.__enter__.return_value = redirect
        response = MagicMock()
        response.status_code = 200
        response.url = "https://release-assets.githubusercontent.com/file"
        response.headers = {"Content-Length": "4"}
        response.iter_content.return_value = [b"test"]
        response.__enter__.return_value = response
        get.side_effect = [redirect, response]
        with TemporaryDirectory() as tmp:
            result = download_release_video(
                "https://github.com/acme/demo/releases/download/v1/input.mp4",
                Path(tmp) / "input.mp4",
                token="test-token",
            )
            self.assertEqual(result.read_bytes(), b"test")
            first_headers = get.call_args_list[0].kwargs["headers"]
            self.assertEqual(first_headers["Authorization"], "Bearer test-token")
            self.assertNotIn("Authorization", get.call_args_list[1].kwargs)

    @patch("denza.video_worker.requests.get")
    def test_rejects_untrusted_redirect_before_following_it(self, get):
        redirect = MagicMock()
        redirect.status_code = 302
        redirect.headers = {"Location": "http://127.0.0.1/private"}
        redirect.__enter__.return_value = redirect
        get.return_value = redirect
        with TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(VideoDownloadError, "untrusted host"):
                download_release_video(
                    "https://github.com/acme/demo/releases/download/v1/input.mp4",
                    Path(tmp) / "input.mp4",
                )
            self.assertEqual(get.call_count, 1)


if __name__ == "__main__":
    unittest.main()
