import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza.advanced_editor import render_transcript_edited_clip


class AdvancedEditorTests(unittest.TestCase):
    def test_requires_authorization_and_approval(self):
        args = dict(words=[], media_duration=10, start_seconds=0, end_seconds=10,
                    authorized=True, approved=False)
        with self.assertRaises(PermissionError):
            render_transcript_edited_clip("in.mp4", "out.mp4", **args)
        args["approved"] = True
        args["authorized"] = False
        with self.assertRaises(PermissionError):
            render_transcript_edited_clip("in.mp4", "out.mp4", **args)

    @patch("denza.advanced_editor.render_authorized_clip")
    def test_passes_merged_edit_suggestions_to_renderer(self, render):
        render.return_value = {"status": "draft_approval_required", "published": False}
        words = [
            {"text": "Hello", "start": 0, "end": 0.3},
            {"text": "um", "start": 2, "end": 2.2},
            {"text": "world", "start": 2.3, "end": 2.7},
        ]
        result = render_transcript_edited_clip(
            "in.mp4", "out.mp4", words=words, media_duration=5,
            start_seconds=0, end_seconds=5, authorized=True, approved=True,
        )
        self.assertFalse(result["published"])
        self.assertTrue(render.call_args.kwargs["remove_ranges"])

    def test_rejects_out_of_bounds_selection(self):
        with self.assertRaises(ValueError):
            render_transcript_edited_clip(
                "in.mp4", "out.mp4", words=[], media_duration=10,
                start_seconds=2, end_seconds=11, authorized=True, approved=True,
            )


if __name__ == "__main__":
    unittest.main()
