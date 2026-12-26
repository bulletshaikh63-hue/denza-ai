import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from denza.clip_workflow import create_clip_drafts


class ClipWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.media = Path(self.tmp.name) / "owner-upload.mp4"
        self.media.write_bytes(b"authorized fixture")

    def tearDown(self):
        self.tmp.cleanup()

    def transcript(self, _path):
        # 16 seconds of word-timed content, split into sentence groups.
        return [
            {"text": "Why", "start": 0, "end": 1},
            {"text": "does", "start": 1, "end": 2},
            {"text": "this", "start": 2, "end": 3},
            {"text": "matter?", "start": 3, "end": 4},
            {"text": "Because", "start": 4, "end": 5},
            {"text": "clear", "start": 5, "end": 6},
            {"text": "examples", "start": 6, "end": 7},
            {"text": "help", "start": 7, "end": 8},
            {"text": "people", "start": 8, "end": 9},
            {"text": "learn", "start": 9, "end": 10},
            {"text": "faster.", "start": 10, "end": 16},
        ]

    def make_batch(self):
        return create_clip_drafts(
            self.media, authorized=True, transcriber=self.transcript,
            provider_name="mock-transcriber", language="en",
            media_duration=16, min_duration=15, max_duration=30,
        )

    def test_creates_approval_only_clip_drafts(self):
        batch = self.make_batch()
        self.assertEqual(batch.status, "approval_required")
        self.assertEqual(batch.provider, "mock-transcriber")
        self.assertTrue(batch.candidates)
        self.assertEqual(batch.candidates[0].scoring_mode, "heuristic")

    def test_render_requires_approval(self):
        batch = self.make_batch()
        from denza.clip_workflow import render_approved_candidate
        with self.assertRaises(PermissionError):
            render_approved_candidate(
                self.media, batch, 0, self.media.parent / "clip.mp4",
                approved=False,
            )

    def test_truthy_non_boolean_approval_is_rejected(self):
        batch = self.make_batch()
        from denza.clip_workflow import render_approved_candidate
        with self.assertRaises(PermissionError):
            render_approved_candidate(
                self.media, batch, 0, self.media.parent / "clip.mp4",
                approved=1,
            )

    def test_boolean_candidate_index_is_rejected(self):
        batch = self.make_batch()
        from denza.clip_workflow import render_approved_candidate
        with self.assertRaises(TypeError):
            render_approved_candidate(
                self.media, batch, True, self.media.parent / "clip.mp4",
                approved=True,
            )

    def test_invalid_batch_is_rejected(self):
        from denza.clip_workflow import render_approved_candidate
        with self.assertRaises(TypeError):
            render_approved_candidate(
                self.media, object(), 0, self.media.parent / "clip.mp4",
                approved=True,
            )

    def test_rejects_unauthorized_source(self):
        with self.assertRaises(PermissionError):
            create_clip_drafts(
                self.media, authorized=False, transcriber=self.transcript,
                provider_name="mock-transcriber",
            )


if __name__ == "__main__":
    unittest.main()
