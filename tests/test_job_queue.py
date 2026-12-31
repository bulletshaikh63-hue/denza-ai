import base64
import json
import unittest
from unittest.mock import MagicMock, patch

from denza.job_queue import VideoJobRecordError, create_job_record, create_live_job_record, update_job_record, validate_job_source


class JobQueueTests(unittest.TestCase):
    @patch("denza.job_queue.requests.put")
    @patch("denza.job_queue.requests.get")
    def test_updates_persistent_job_status(self, get, put):
        original = {
            "job_id": "job-123",
            "status": "running",
            "source_url": "https://github.com/acme/demo/releases/download/v1/source.mp4",
            "created_at": "2026-12-27T00:00:00+00:00",
        }
        get_response = MagicMock()
        get_response.status_code = 200
        get_response.json.return_value = {
            "content": base64.b64encode(json.dumps(original).encode()).decode(),
            "sha": "old-sha",
        }
        get.return_value = get_response
        put_response = MagicMock()
        put_response.status_code = 200
        put.return_value = put_response

        updated = update_job_record(
            "job-123", "completed", "acme/denza-ai", "token", "main",
            {"run_id": 42, "artifact_name": "denza-clips-42", "source_url": "https://invalid.example/"},
        )

        self.assertEqual(updated["status"], "completed")
        self.assertEqual(updated["run_id"], 42)
        self.assertEqual(updated["artifact_name"], "denza-clips-42")
        self.assertEqual(updated["source_url"], original["source_url"])
        self.assertTrue(updated["updated_at"])
        body = put.call_args.kwargs["json"]
        saved = json.loads(base64.b64decode(body["content"]).decode())
        self.assertEqual(saved["status"], "completed")
        self.assertEqual(body["sha"], "old-sha")

    @patch("denza.job_queue.requests.put")
    @patch("denza.job_queue.requests.get")
    def test_accepts_live_capture_progress_states(self, get, put):
        original = {"job_id": "live-123", "status": "capturing"}
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {
            "content": base64.b64encode(json.dumps(original).encode()).decode(),
            "sha": "old-sha",
        }
        get.return_value = response
        saved = MagicMock()
        saved.status_code = 200
        put.return_value = saved
        for state in ("capturing", "processing"):
            updated = update_job_record("live-123", state,
                "acme/denza-ai", "token")
            self.assertEqual(updated["status"], state)

    @patch("denza.job_queue.requests.put")
    @patch("denza.job_queue.requests.get")
    def test_retries_concurrent_job_record_update_conflict(self, get, put):
        first = {"job_id": "job-race", "status": "capturing"}
        second = {"job_id": "job-race", "status": "processing"}
        def response_for(record, sha):
            response = MagicMock()
            response.status_code = 200
            response.json.return_value = {
                "content": base64.b64encode(json.dumps(record).encode()).decode(),
                "sha": sha,
            }
            return response
        get.side_effect = [response_for(first, "sha-one"), response_for(second, "sha-two")]
        conflict = MagicMock()
        conflict.status_code = 409
        success = MagicMock()
        success.status_code = 200
        put.side_effect = [conflict, success]

        updated = update_job_record("job-race", "processing", "acme/denza-ai", "token")

        self.assertEqual(updated["status"], "processing")
        self.assertEqual(get.call_count, 2)
        self.assertEqual(put.call_count, 2)
        second_body = put.call_args_list[1].kwargs["json"]
        self.assertEqual(second_body["sha"], "sha-two")
        saved = json.loads(base64.b64decode(second_body["content"]).decode())
        self.assertEqual(saved["status"], "processing")

    @patch("denza.job_queue.requests.put")
    @patch("denza.job_queue.requests.get")
    def test_stops_after_three_consecutive_sha_conflicts(self, get, put):
        original = {"job_id": "job-busy", "status": "running"}
        def response_for(index):
            response = MagicMock()
            response.status_code = 200
            response.json.return_value = {
                "content": base64.b64encode(json.dumps(original).encode()).decode(),
                "sha": f"sha-{index}",
            }
            return response
        get.side_effect = [response_for(i) for i in range(3)]
        conflict = MagicMock()
        conflict.status_code = 409
        put.side_effect = [conflict, conflict, conflict]

        with self.assertRaisesRegex(VideoJobRecordError, "changed repeatedly"):
            update_job_record("job-busy", "processing", "acme/denza-ai", "token")

        self.assertEqual(get.call_count, 3)
        self.assertEqual(put.call_count, 3)

    @patch("denza.job_queue.requests.put")
    @patch("denza.job_queue.requests.get")
    def test_prevents_terminal_job_status_from_regressing(self, get, put):
        original = {"job_id": "job-final", "status": "completed"}
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {
            "content": base64.b64encode(json.dumps(original).encode()).decode(),
            "sha": "final-sha",
        }
        get.return_value = response

        with self.assertRaisesRegex(VideoJobRecordError, "completed -> running"):
            update_job_record("job-final", "running", "acme/denza-ai", "token")

        put.assert_not_called()

    @patch("denza.job_queue.requests.put")
    @patch("denza.job_queue.requests.get")
    def test_allows_explicit_failed_job_retry_to_running(self, get, put):
        original = {"job_id": "job-retry", "status": "failed"}
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {
            "content": base64.b64encode(json.dumps(original).encode()).decode(),
            "sha": "failed-sha",
        }
        get.return_value = response
        saved = MagicMock()
        saved.status_code = 200
        put.return_value = saved

        updated = update_job_record("job-retry", "running", "acme/denza-ai", "token")

        self.assertEqual(updated["status"], "running")
        put.assert_called_once()

    @patch("denza.job_queue.requests.put")
    @patch("denza.job_queue.requests.get")
    def test_rejects_skipped_job_status_transition(self, get, put):
        original = {"job_id": "job-skip", "status": "queued"}
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {
            "content": base64.b64encode(json.dumps(original).encode()).decode(),
            "sha": "queued-sha",
        }
        get.return_value = response

        with self.assertRaisesRegex(VideoJobRecordError, "queued -> completed"):
            update_job_record("job-skip", "completed", "acme/denza-ai", "token")

        put.assert_not_called()

    @patch("denza.job_queue.requests.get")
    def test_rejects_invalid_job_id_before_network_access(self, get):
        with self.assertRaises(VideoJobRecordError):
            update_job_record("../secret", "running", "acme/denza-ai", "token")
        get.assert_not_called()

    @patch("denza.job_queue.requests.get")
    def test_rejects_missing_token(self, get):
        with self.assertRaises(VideoJobRecordError):
            update_job_record("job-123", "running", "acme/denza-ai", "")
        get.assert_not_called()

    @patch("denza.job_queue.requests.get")
    def test_validates_long_video_source_against_running_job(self, get):
        original = {
            "job_id": "job-source-1",
            "status": "running",
            "source_url": "https://github.com/acme/demo/releases/download/v1/source.mp4",
        }
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {
            "content": base64.b64encode(json.dumps(original).encode()).decode(),
            "sha": "source-sha",
        }
        get.return_value = response

        record = validate_job_source(
            "job-source-1", original["source_url"], "acme/denza-ai", "token"
        )

        self.assertEqual(record["job_id"], "job-source-1")
        self.assertEqual(record["status"], "running")
        get.assert_called_once()

    @patch("denza.job_queue.requests.get")
    def test_rejects_dispatched_source_mismatch(self, get):
        original = {
            "job_id": "job-source-2",
            "status": "running",
            "source_url": "https://github.com/acme/demo/releases/download/v1/source.mp4",
        }
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {
            "content": base64.b64encode(json.dumps(original).encode()).decode(),
            "sha": "source-sha",
        }
        get.return_value = response

        with self.assertRaisesRegex(VideoJobRecordError, "does not match"):
            validate_job_source(
                "job-source-2", "https://github.com/acme/demo/releases/download/v2/other.mp4",
                "acme/denza-ai", "token"
            )

    @patch("denza.job_queue.requests.get")
    def test_validates_live_stream_source_field(self, get):
        original = {
            "job_id": "live-source-1",
            "status": "running",
            "source_type": "authorized_hls_live",
            "stream_url": "https://media.example/live/index.m3u8",
        }
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {
            "content": base64.b64encode(json.dumps(original).encode()).decode(),
            "sha": "live-sha",
        }
        get.return_value = response

        record = validate_job_source(
            "live-source-1", original["stream_url"], "acme/denza-ai", "token",
            source_field="stream_url"
        )

        self.assertEqual(record["stream_url"], original["stream_url"])

    @patch("denza.job_queue.requests.get")
    def test_rejects_unknown_source_type(self, get):
        original = {
            "job_id": "job-source-unknown",
            "status": "running",
            "source_type": "external_unknown",
            "source_url": "https://github.com/acme/demo/releases/download/v1/source.mp4",
        }
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {
            "content": base64.b64encode(json.dumps(original).encode()).decode(),
            "sha": "unknown-sha",
        }
        get.return_value = response

        with self.assertRaisesRegex(VideoJobRecordError, "Unknown video job source type"):
            validate_job_source(
                "job-source-unknown", original["source_url"], "acme/denza-ai", "token"
            )

    @patch("denza.job_queue.requests.get")
    def test_rejects_worker_type_mismatch(self, get):
        original = {
            "job_id": "live-source-type",
            "status": "running",
            "source_type": "authorized_hls_live",
            "stream_url": "https://media.example/live/index.m3u8",
        }
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {
            "content": base64.b64encode(json.dumps(original).encode()).decode(),
            "sha": "live-sha",
        }
        get.return_value = response

        with self.assertRaisesRegex(VideoJobRecordError, "Worker type"):
            validate_job_source(
                "live-source-type", original["stream_url"], "acme/denza-ai", "token",
                source_field="source_url"
            )

    @patch("denza.job_queue.requests.get")
    def test_validates_live_resume_run_id_against_queue_record(self, get):
        original = {
            "job_id": "live-resume-1",
            "status": "running",
            "source_type": "authorized_hls_live",
            "stream_url": "https://media.example/live/index.m3u8",
            "resume_run_id": "123456",
        }
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {
            "content": base64.b64encode(json.dumps(original).encode()).decode(),
            "sha": "resume-sha",
        }
        get.return_value = response

        record = validate_job_source(
            "live-resume-1", original["stream_url"], "acme/denza-ai", "token",
            source_field="stream_url", resume_run_id="123456"
        )

        self.assertEqual(record["resume_run_id"], "123456")

    @patch("denza.job_queue.requests.get")
    def test_rejects_mismatched_live_resume_run_id(self, get):
        original = {
            "job_id": "live-resume-2",
            "status": "running",
            "source_type": "authorized_hls_live",
            "stream_url": "https://media.example/live/index.m3u8",
            "resume_run_id": "123456",
        }
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {
            "content": base64.b64encode(json.dumps(original).encode()).decode(),
            "sha": "resume-sha",
        }
        get.return_value = response

        with self.assertRaisesRegex(VideoJobRecordError, "resume run"):
            validate_job_source(
                "live-resume-2", original["stream_url"], "acme/denza-ai", "token",
                source_field="stream_url", resume_run_id="654321"
            )

    @patch("denza.job_queue.requests.get")
    def test_validates_carousel_topic_against_queue_record(self, get):
        original = {
            "job_id": "carousel-topic-1",
            "status": "running",
            "source_type": "topic_carousel",
            "source_url": "https://example.com/article",
            "topic": "AI tools for creators",
        }
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {
            "content": base64.b64encode(json.dumps(original).encode()).decode(),
            "sha": "carousel-sha",
        }
        get.return_value = response

        record = validate_job_source(
            "carousel-topic-1", original["source_url"], "acme/denza-ai", "token",
            topic=original["topic"]
        )

        self.assertEqual(record["topic"], original["topic"])

    @patch("denza.job_queue.requests.get")
    def test_rejects_carousel_topic_mismatch(self, get):
        original = {
            "job_id": "carousel-topic-2",
            "status": "running",
            "source_type": "topic_carousel",
            "source_url": "https://example.com/article",
            "topic": "AI tools for creators",
        }
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {
            "content": base64.b64encode(json.dumps(original).encode()).decode(),
            "sha": "carousel-sha",
        }
        get.return_value = response

        with self.assertRaisesRegex(VideoJobRecordError, "carousel topic"):
            validate_job_source(
                "carousel-topic-2", original["source_url"], "acme/denza-ai", "token",
                topic="A different topic"
            )

    @patch("denza.job_queue.requests.get")
    def test_rejects_source_validation_before_worker_is_running(self, get):
        original = {
            "job_id": "job-source-queued",
            "status": "queued",
            "source_url": "https://github.com/acme/demo/releases/download/v1/source.mp4",
        }
        response = MagicMock()
        response.status_code = 200
        response.json.return_value = {
            "content": base64.b64encode(json.dumps(original).encode()).decode(),
            "sha": "queued-sha",
        }
        get.return_value = response

        with self.assertRaisesRegex(VideoJobRecordError, "must be running"):
            validate_job_source(
                "job-source-queued", original["source_url"], "acme/denza-ai", "token"
            )

    @patch("denza.job_queue.requests.put")
    def test_creates_queued_long_video_record(self, put):
        response = MagicMock()
        response.status_code = 201
        put.return_value = response
        record = create_job_record(
            "job-new", "https://github.com/acme/demo/releases/download/v1/source.mp4",
            "acme/denza-ai", "token", details={"max_clips": 3, "status": "completed"},
        )
        self.assertEqual(record["status"], "queued")
        self.assertEqual(record["source_type"], "long_video")
        self.assertEqual(record["max_clips"], 3)
        self.assertNotEqual(record["status"], "completed")
        body = put.call_args.kwargs["json"]
        self.assertEqual(body["branch"], "main")

    @patch("denza.job_queue.requests.put")
    def test_rejects_non_release_source_before_creating_record(self, put):
        with self.assertRaises(VideoJobRecordError):
            create_job_record("job-new", "https://example.com/video.mp4", "acme/denza-ai", "token")
        put.assert_not_called()

    @patch("denza.job_queue.requests.put")
    def test_rejects_credentials_and_query_in_release_url(self, put):
        urls = [
            "https://user:pass@github.com/acme/demo/releases/download/v1/source.mp4",
            "https://github.com/acme/demo/releases/download/v1/source.mp4?token=secret",
        ]
        for url in urls:
            with self.subTest(url=url), self.assertRaises(VideoJobRecordError):
                create_job_record("job-new", url, "acme/denza-ai", "token")
        put.assert_not_called()

    @patch("denza.job_queue.requests.put")
    @patch.dict("denza.job_queue.os.environ", {"DENZA_LIVE_ALLOWED_HOSTS": "media.example"})
    def test_creates_allowlisted_live_job_record(self, put):
        response = MagicMock()
        response.status_code = 201
        put.return_value = response
        record = create_live_job_record(
            "live-job-1", "https://media.example/live/index.m3u8",
            "acme/denza-ai", "token", resume_run_id="12345",
            details={"capture_seconds": 300, "max_clips": 3},
        )
        self.assertEqual(record["status"], "queued")
        self.assertEqual(record["source_type"], "authorized_hls_live")
        self.assertEqual(record["stream_url"], "https://media.example/live/index.m3u8")
        self.assertEqual(record["resume_run_id"], "12345")
        self.assertEqual(record["max_clips"], 3)

    @patch("denza.job_queue.requests.put")
    @patch.dict("denza.job_queue.os.environ", {"DENZA_LIVE_ALLOWED_HOSTS": "media.example"})
    def test_rejects_non_allowlisted_live_host(self, put):
        with self.assertRaisesRegex(VideoJobRecordError, "DENZA_LIVE_ALLOWED_HOSTS"):
            create_live_job_record(
                "live-job-2", "https://other.example/live/index.m3u8",
                "acme/denza-ai", "token",
            )
        put.assert_not_called()



if __name__ == "__main__":
    unittest.main()
