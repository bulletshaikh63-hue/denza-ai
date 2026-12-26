import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza.recording_clips import RecordingMetadata, create_recording_clip_drafts


class RecordingClipTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.media = Path(self.tmp.name) / "completed-stream.mp4"
        self.media.write_bytes(b"authorized recording")

    def tearDown(self):
        self.tmp.cleanup()

    def transcriber(self, _path):
        return [
            {"text":"Why", "start":0, "end":4},
            {"text":"does", "start":4, "end":8},
            {"text":"this", "start":8, "end":12},
            {"text":"matter?", "start":12, "end":16},
        ]

    def metadata(self, **changes):
        values = dict(recording_id="rec-1", owner_account_id="page-1",
                      status="completed", media_path=str(self.media), authorized=True)
        values.update(changes)
        return RecordingMetadata(**values)

    def test_creates_approval_only_drafts_for_completed_recording(self):
        batch = create_recording_clip_drafts(self.metadata(), selected_account_id="page-1",
            transcriber=self.transcriber, provider_name="test-adapter",
            media_duration=16, min_duration=15, max_duration=30)
        self.assertEqual(batch.status, "approval_required")
        self.assertTrue(batch.candidates)

    def test_rejects_other_account_and_missing_authorization(self):
        with self.assertRaises(PermissionError):
            create_recording_clip_drafts(self.metadata(), selected_account_id="page-2",
                transcriber=self.transcriber, provider_name="test-adapter")
        with self.assertRaises(PermissionError):
            create_recording_clip_drafts(self.metadata(authorized=False), selected_account_id="page-1",
                transcriber=self.transcriber, provider_name="test-adapter")

    def test_rejects_recording_not_completed_or_missing_file(self):
        with self.assertRaises(ValueError):
            create_recording_clip_drafts(self.metadata(status="processing"), selected_account_id="page-1",
                transcriber=self.transcriber, provider_name="test-adapter")
        with self.assertRaises(FileNotFoundError):
            create_recording_clip_drafts(self.metadata(media_path=str(self.media.parent / "missing.mp4")),
                selected_account_id="page-1", transcriber=self.transcriber, provider_name="test-adapter")

    def test_rejects_empty_recording_id_and_unselected_account(self):
        with self.assertRaises(ValueError):
            create_recording_clip_drafts(self.metadata(recording_id=" "), selected_account_id="page-1",
                transcriber=self.transcriber, provider_name="test-adapter")
        with self.assertRaises(ValueError):
            create_recording_clip_drafts(self.metadata(), selected_account_id=" ",
                transcriber=self.transcriber, provider_name="test-adapter")

    def test_rejects_non_string_or_control_character_metadata(self):
        for field, value in (("recording_id", 123), ("owner_account_id", None),
                             ("status", True), ("media_path", 5),
                             ("recording_id", "rec\n1")):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                create_recording_clip_drafts(self.metadata(**{field:value}),
                    selected_account_id="page-1", transcriber=self.transcriber,
                    provider_name="test-adapter")

    def test_rejects_oversized_metadata(self):
        with self.assertRaises(ValueError):
            create_recording_clip_drafts(self.metadata(recording_id="r" * 129),
                selected_account_id="page-1", transcriber=self.transcriber,
                provider_name="test-adapter")


if __name__ == "__main__":
    unittest.main()
