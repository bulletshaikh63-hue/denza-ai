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
        for kwargs in ({"media_duration":0}, {"media_duration":True},
                       {"media_duration":"4"}, {"media_duration":4,"padding":False}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                build_edit_plan([], **kwargs)

    def test_skips_malformed_and_non_finite_timestamps(self):
        edits = build_edit_plan([
            {"text":"good", "start":0, "end":0.3},
            {"text":"bad", "start":"0", "end":1},
            {"text":"nan", "start":float("nan"), "end":2},
            {"text":7, "start":0, "end":1},
            {"text":"bool", "start":False, "end":1},
            None,
        ], media_duration=4)
        self.assertEqual(edits, [])

    def test_rejects_non_finite_thresholds(self):
        with self.assertRaises(ValueError):
            build_edit_plan([], media_duration=float("inf"))

    def test_rejects_invalid_filler_word_configuration(self):
        for words in ("um", ["um", 3]):
            with self.subTest(words=words), self.assertRaises(ValueError):
                build_edit_plan([], media_duration=4, filler_words=words)


if __name__ == "__main__":
    unittest.main()
