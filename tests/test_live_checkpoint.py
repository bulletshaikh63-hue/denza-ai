import json
import tempfile
import unittest
from pathlib import Path

from denza.live_checkpoint import (
    completed_result,
    load_checkpoint,
    save_completed_segment,
    save_failed_segment,
    segment_fingerprint,
)


class LiveCheckpointTests(unittest.TestCase):
    def test_completed_segment_is_skipped_only_when_hash_and_outputs_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "live_segment_002.mp4"
            source.write_bytes(b"source-video")
            output = root / "clips"
            output.mkdir()
            (output / "clip.mp4").write_bytes(b"clip")
            (output / "clip.srt").write_text("captions", encoding="utf-8")
            result = {
                "source_segment": source.name,
                "clips": [{"video": "clip.mp4", "captions": "clip.srt"}],
            }
            checkpoint_path = output / "checkpoint.json"
            checkpoint = save_completed_segment(checkpoint_path, source, result)
            self.assertEqual(checkpoint["segments"][source.name]["sha256"], segment_fingerprint(source))
            self.assertEqual(completed_result(checkpoint, source, output), result)

            source.write_bytes(b"changed-source")
            self.assertIsNone(completed_result(checkpoint, source, output))

    def test_missing_clip_output_invalidates_completed_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "live_segment_000.mp4"
            source.write_bytes(b"video")
            output = root / "clips"
            output.mkdir()
            (output / "clip.mp4").write_bytes(b"clip")
            (output / "clip.srt").write_text("caption", encoding="utf-8")
            result = {"clips": [{"video": "clip.mp4", "captions": "clip.srt"}]}
            checkpoint = save_completed_segment(output / "checkpoint.json", source, result)
            (output / "clip.mp4").unlink()
            self.assertIsNone(completed_result(checkpoint, source, output))

    def test_failed_attempt_count_persists_and_completed_result_replaces_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "live_segment_001.mp4"
            source.write_bytes(b"video")
            checkpoint_path = root / "checkpoint.json"
            save_failed_segment(checkpoint_path, source, "transcription unavailable")
            failed = save_failed_segment(checkpoint_path, source, "retry failed")
            self.assertEqual(failed["segments"][source.name]["attempts"], 2)
            output = root / "clips"
            output.mkdir()
            (output / "clip.mp4").write_bytes(b"clip")
            (output / "clip.srt").write_text("caption", encoding="utf-8")
            result = {"clips": [{"video": "clip.mp4", "captions": "clip.srt"}]}
            saved = save_completed_segment(checkpoint_path, source, result)
            self.assertEqual(saved["segments"][source.name]["status"], "completed")
            self.assertEqual(completed_result(load_checkpoint(checkpoint_path), source, output), result)

    def test_rejects_malformed_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "checkpoint.json"
            path.write_text(json.dumps({"version": 9, "segments": {}}), encoding="utf-8")
            with self.assertRaises(Exception):
                load_checkpoint(path)


if __name__ == "__main__":
    unittest.main()
