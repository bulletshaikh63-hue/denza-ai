import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from denza.live_capture import LiveCaptureError, capture_hls_segments, capture_hls_stream, validate_hls_playlist


PLAYLIST = """#EXTM3U
#EXT-X-TARGETDURATION:6
#EXTINF:6.0,
segment-001.ts
#EXTINF:6.0,
segment-002.ts
"""


class LiveCaptureTests(unittest.TestCase):
    def setUp(self):
        resolver = patch("denza.live_capture._resolve_public_host", return_value=True)
        resolver.start()
        self.addCleanup(resolver.stop)

    @patch("denza.live_capture._resolve_public_host", return_value=False)
    def test_rejects_allowlisted_host_resolving_to_private_or_untrusted_ip(self, resolve):
        with self.assertRaisesRegex(LiveCaptureError, "public IP"):
            validate_hls_playlist("https://media.example/live/index.m3u8", {"media.example"})
        resolve.assert_called_once_with("media.example")

    @patch("denza.live_capture.requests.get")
    def test_accepts_media_playlist_on_explicit_allowlist(self, get):
        response = MagicMock()
        response.__enter__.return_value = response
        response.encoding = "utf-8"
        response.headers = {}
        response.status_code = 200
        response.headers = {"Content-Length": str(len(PLAYLIST.encode()))}
        response.encoding = "utf-8"
        response.headers = {}
        response.iter_content.return_value = [PLAYLIST.encode()]
        get.return_value = response
        url, host = validate_hls_playlist("https://media.example/live/index.m3u8", {"media.example"})
        self.assertEqual(url, "https://media.example/live/index.m3u8")
        self.assertEqual(host, "media.example")
        get.assert_called_once()

    @patch("denza.live_capture.requests.get")
    def test_rejects_playlist_with_too_many_segment_references(self, get):
        response = MagicMock()
        response.__enter__.return_value = response
        response.encoding = "utf-8"
        response.headers = {}
        response.status_code = 200
        playlist = "#EXTM3U\\n" + "".join(f"segment-{index}.ts\\n" for index in range(5001))
        response.iter_content.return_value = [playlist.encode()]
        get.return_value = response
        with self.assertRaisesRegex(LiveCaptureError, "too many"):
            validate_hls_playlist("https://media.example/live/index.m3u8", {"media.example"})

    @patch("denza.live_capture.requests.get")
    def test_rejects_oversized_playlist_from_content_length_before_reading(self, get):
        response = MagicMock()
        response.__enter__.return_value = response
        response.encoding = "utf-8"
        response.headers = {}
        response.status_code = 200
        response.headers = {"Content-Length": str(2 * 1024 * 1024 + 1)}
        get.return_value = response
        with self.assertRaises(LiveCaptureError):
            validate_hls_playlist("https://media.example/live/index.m3u8", {"media.example"})
        response.iter_content.assert_not_called()

    @patch("denza.live_capture.requests.get")
    def test_rejects_chunked_playlist_that_exceeds_size_limit(self, get):
        response = MagicMock()
        response.__enter__.return_value = response
        response.encoding = "utf-8"
        response.headers = {}
        response.status_code = 200
        response.headers = {}
        response.iter_content.return_value = [b"#EXTM3U", b"x" * (2 * 1024 * 1024 + 1)]
        get.return_value = response
        with self.assertRaises(LiveCaptureError):
            validate_hls_playlist("https://media.example/live/index.m3u8", {"media.example"})

    def test_rejects_malformed_url_port_as_live_capture_error(self):
        for url in (
            "https://media.example:invalid/live/index.m3u8",
            "https://media.example:99999/live/index.m3u8",
        ):
            with self.subTest(url=url), self.assertRaises(LiveCaptureError):
                validate_hls_playlist(url, {"media.example"})

    @patch("denza.live_capture.requests.get")
    def test_rejects_unlisted_host_before_network_access(self, get):
        with self.assertRaises(LiveCaptureError):
            validate_hls_playlist("https://other.example/live/index.m3u8", {"media.example"})
        get.assert_not_called()

    def test_rejects_ip_literal_even_if_allowlisted(self):
        with self.assertRaises(LiveCaptureError):
            validate_hls_playlist("https://127.0.0.1/live/index.m3u8", {"127.0.0.1"})

    def test_rejects_local_hostname_even_if_allowlisted(self):
        with self.assertRaises(LiveCaptureError):
            validate_hls_playlist("https://localhost/live/index.m3u8", {"localhost"})

    @patch("denza.live_capture.requests.get")
    def test_rejects_cross_host_segments(self, get):
        response = MagicMock()
        response.__enter__.return_value = response
        response.encoding = "utf-8"
        response.headers = {}
        response.status_code = 200
        response.iter_content.return_value = [PLAYLIST.replace("segment-001.ts", "https://evil.example/segment.ts").encode()]
        get.return_value = response
        with self.assertRaises(LiveCaptureError):
            validate_hls_playlist("https://media.example/live/index.m3u8", {"media.example"})

    @patch("denza.live_capture.requests.get")
    def test_rejects_segment_urls_using_custom_ports_or_credentials(self, get):
        for segment in (
            "https://media.example:8443/segment.ts",
            "https://user:pass@media.example/segment.ts",
            "https://media.example:invalid/segment.ts",
        ):
            response = MagicMock()
            response.__enter__.return_value = response
            response.encoding = "utf-8"
            response.headers = {}
            response.status_code = 200
            response.iter_content.return_value = [PLAYLIST.replace("segment-001.ts", segment).encode()]
            get.return_value = response
            with self.subTest(segment=segment), self.assertRaises(LiveCaptureError):
                validate_hls_playlist("https://media.example/live/index.m3u8", {"media.example"})

    @patch("denza.live_capture.requests.get")
    def test_rejects_master_playlist(self, get):
        response = MagicMock()
        response.__enter__.return_value = response
        response.encoding = "utf-8"
        response.headers = {}
        response.status_code = 200
        response.iter_content.return_value = [b"#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1000\nvariant.m3u8"]
        get.return_value = response
        with self.assertRaises(LiveCaptureError):
            validate_hls_playlist("https://media.example/live/master.m3u8", {"media.example"})

    @patch("denza.live_capture.requests.get")
    def test_rejects_redirects(self, get):
        response = MagicMock()
        response.__enter__.return_value = response
        response.encoding = "utf-8"
        response.headers = {}
        response.status_code = 302
        get.return_value = response
        with self.assertRaises(LiveCaptureError):
            validate_hls_playlist("https://media.example/live/index.m3u8", {"media.example"})

    @patch("denza.live_capture.subprocess.run")
    @patch("denza.live_capture.requests.get")
    def test_captures_with_bounded_ffmpeg_duration(self, get, run):
        response = MagicMock()
        response.__enter__.return_value = response
        response.encoding = "utf-8"
        response.headers = {}
        response.status_code = 200
        response.iter_content.return_value = [PLAYLIST.encode()]
        get.return_value = response

        def fake_run(command, **kwargs):
            Path(command[-1]).write_bytes(b"captured")
            return MagicMock(returncode=0, stderr="")
        run.side_effect = fake_run
        with TemporaryDirectory() as tmp:
            result = capture_hls_stream(
                "https://media.example/live/index.m3u8", Path(tmp) / "capture.mp4",
                duration_seconds=60, allowed_hosts={"media.example"})
            self.assertEqual(result.read_bytes(), b"captured")
        command = run.call_args.args[0]
        self.assertEqual(command[command.index("-t") + 1], "60")
        self.assertIn("https,tls,tcp,crypto", command)

    @patch("denza.live_capture.time.sleep")
    @patch("denza.live_capture.subprocess.Popen")
    @patch("denza.live_capture.requests.get")
    def test_incremental_capture_processes_closed_segments_before_exit(self, get, popen, sleep):
        from io import StringIO
        from denza.live_capture import capture_hls_segments_incremental
        response = MagicMock()
        response.__enter__.return_value = response
        response.encoding = "utf-8"
        response.headers = {}
        response.status_code = 200
        response.iter_content.return_value = [PLAYLIST.encode()]
        get.return_value = response
        process = MagicMock()
        process.poll.side_effect = [None, None, 0]
        process.returncode = 0
        process.stderr = StringIO("")
        popen.return_value = process
        callbacks = []
        with TemporaryDirectory() as tmp:
            def create_files():
                pattern = popen.call_args.args[0][-1]
                Path(pattern.replace("%03d", "000")).write_bytes(b"segment-one")
                Path(pattern.replace("%03d", "001")).write_bytes(b"segment-two")
            poll_count = [0]
            def poll():
                poll_count[0] += 1
                if poll_count[0] == 1:
                    create_files()
                return [None, None, 0][poll_count[0] - 1]
            process.poll.side_effect = poll
            files = capture_hls_segments_incremental(
                "https://media.example/live/index.m3u8", Path(tmp) / "segments",
                duration_seconds=120, segment_seconds=60, allowed_hosts={"media.example"},
                on_segment=lambda path: callbacks.append(path.name))
            self.assertEqual(len(files), 2)
            self.assertEqual(callbacks, ["live_segment_000.mp4", "live_segment_001.mp4"])

    @patch("denza.live_capture.subprocess.run")
    @patch("denza.live_capture.requests.get")
    def test_captures_rolling_mp4_segments(self, get, run):
        response = MagicMock()
        response.__enter__.return_value = response
        response.encoding = "utf-8"
        response.headers = {}
        response.status_code = 200
        response.iter_content.return_value = [PLAYLIST.encode()]
        get.return_value = response

        def fake_run(command, **kwargs):
            pattern = command[-1]
            Path(pattern.replace("%03d", "000")).write_bytes(b"segment-one")
            Path(pattern.replace("%03d", "001")).write_bytes(b"segment-two")
            return MagicMock(returncode=0, stderr="")
        run.side_effect = fake_run
        with TemporaryDirectory() as tmp:
            files = capture_hls_segments(
                "https://media.example/live/index.m3u8", Path(tmp) / "segments",
                duration_seconds=120, segment_seconds=60, allowed_hosts={"media.example"})
            self.assertEqual(len(files), 2)
            self.assertEqual(files[0].name, "live_segment_000.mp4")
        command = run.call_args.args[0]
        self.assertEqual(command[command.index("-segment_time") + 1], "60")
        self.assertIn("segment", command)

    @patch("denza.live_capture.time.sleep")
    @patch("denza.live_capture.subprocess.run")
    @patch("denza.live_capture.requests.get")
    def test_retries_success_exit_without_output(self, get, run, sleep):
        response = MagicMock()
        response.__enter__.return_value = response
        response.encoding = "utf-8"
        response.headers = {}
        response.status_code = 200
        response.iter_content.return_value = [PLAYLIST.encode()]
        get.return_value = response

        def fake_run(command, **kwargs):
            if run.call_count == 1:
                return MagicMock(returncode=0, stderr="")
            Path(command[-1].replace("%03d", "000")).write_bytes(b"late-segment")
            return MagicMock(returncode=0, stderr="")
        run.side_effect = fake_run
        with TemporaryDirectory() as tmp:
            files = capture_hls_segments(
                "https://media.example/live/index.m3u8", Path(tmp) / "segments",
                duration_seconds=120, segment_seconds=60, allowed_hosts={"media.example"})
            self.assertEqual(files[0].read_bytes(), b"late-segment")
        self.assertEqual(run.call_count, 2)
        sleep.assert_called_once_with(1)

    @patch("denza.live_capture.time.sleep")
    @patch("denza.live_capture.subprocess.run")
    @patch("denza.live_capture.requests.get")
    def test_retries_transient_capture_failure_before_any_segment(self, get, run, sleep):
        response = MagicMock()
        response.__enter__.return_value = response
        response.encoding = "utf-8"
        response.headers = {}
        response.status_code = 200
        response.iter_content.return_value = [PLAYLIST.encode()]
        get.return_value = response

        def fake_run(command, **kwargs):
            if run.call_count == 1:
                return MagicMock(returncode=1, stderr="temporary network reset")
            Path(command[-1].replace("%03d", "000")).write_bytes(b"recovered-segment")
            return MagicMock(returncode=0, stderr="")
        run.side_effect = fake_run
        with TemporaryDirectory() as tmp:
            files = capture_hls_segments(
                "https://media.example/live/index.m3u8", Path(tmp) / "segments",
                duration_seconds=120, segment_seconds=60, allowed_hosts={"media.example"})
            self.assertEqual(len(files), 1)
            self.assertEqual(files[0].read_bytes(), b"recovered-segment")
        self.assertEqual(run.call_count, 2)
        sleep.assert_called_once_with(1)

    @patch("denza.live_capture.subprocess.run")
    @patch("denza.live_capture.requests.get")
    def test_preserves_completed_segments_when_live_source_disconnects(self, get, run):
        response = MagicMock()
        response.__enter__.return_value = response
        response.encoding = "utf-8"
        response.headers = {}
        response.status_code = 200
        response.iter_content.return_value = [PLAYLIST.encode()]
        get.return_value = response

        def fake_run(command, **kwargs):
            Path(command[-1].replace("%03d", "000")).write_bytes(b"usable-segment")
            return MagicMock(returncode=1, stderr="stream disconnected")
        run.side_effect = fake_run
        with TemporaryDirectory() as tmp:
            files = capture_hls_segments(
                "https://media.example/live/index.m3u8", Path(tmp) / "segments",
                duration_seconds=120, segment_seconds=60, allowed_hosts={"media.example"})
            self.assertEqual(len(files), 1)
            self.assertEqual(files[0].read_bytes(), b"usable-segment")

    def test_rejects_unbounded_duration_and_non_mp4_output(self):
        with self.assertRaises(LiveCaptureError):
            capture_hls_stream("https://media.example/live/index.m3u8", "/tmp/capture.mp4", 3600, {"media.example"})
        with self.assertRaises(LiveCaptureError):
            capture_hls_stream("https://media.example/live/index.m3u8", "/tmp/capture.ts", 60, {"media.example"})


if __name__ == "__main__":
    unittest.main()
