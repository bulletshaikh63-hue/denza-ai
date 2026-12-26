import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza.edit_plan import build_edit_plan


class EditPlanTests(unittest.TestCase):
    def test_detects_silence_and_filler_as_suggestions(self):
        edits = build_edit_plan([
            {"text":"Hello", "start":0, "end":0.4},
            {"text":"um", "start":2, "end":2.2},
            {"text":"world.", "start":2.3, "end":2.8},
        ], media_duration=4, silence_threshold=0.8)
        self.assertEqual([e.kind for e in edits], ["silence", "filler"])
        self.assertTrue(all(e.end > e.start for e in edits))

    def test_ignores_invalid_segments(self):
        self.assertEqual(build_edit_plan([{"text":"bad","start":3,"end":2}], media_duration=4), [])

    def test_rejects_invalid_thresholds(self):
        with self.assertRaises(ValueError):
            build_edit_plan([], media_duration=0)


if __name__ == "__main__":
    unittest.main()
