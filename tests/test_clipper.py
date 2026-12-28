import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from denza.clipper import Word, rank_clip_candidates


class ClipRankingTests(unittest.TestCase):
    def sample(self):
        text = [
            ("Why", 0, 0.4), ("do", 0.4, 0.6), ("creators", 0.6, 1.1),
            ("make", 1.1, 1.4), ("this", 1.4, 1.6), ("mistake?", 1.6, 2.2),
            ("Because", 2.4, 2.9), ("they", 2.9, 3.2), ("skip", 3.2, 3.6),
            ("the", 3.6, 3.8), ("research.", 3.8, 4.5),
        ]
        # Stretch timestamps to create a valid short-form window.
        return [Word(t, s * 5, e * 5) for t, s, e in text]

    def test_empty_transcript_returns_empty(self):
        self.assertEqual(rank_clip_candidates([]), [])

    def test_rejects_invalid_duration_bounds(self):
        with self.assertRaises(ValueError):
            rank_clip_candidates(self.sample(), min_duration=60, max_duration=15)

    def test_returns_ranked_heuristic_drafts(self):
        result = rank_clip_candidates(self.sample(), min_duration=15, max_duration=60)
        self.assertTrue(result)
        self.assertEqual(result[0].scoring_mode, "heuristic")
        self.assertGreaterEqual(result[0].score, 0)
        self.assertLessEqual(result[0].score, 100)
        self.assertTrue(result[0].transcript)
        self.assertIn("opening contains a hook cue", result[0].reasons)

    def test_injected_semantic_judge_marks_hybrid(self):
        def judge(text, start, end):
            return 94, "clear setup and payoff"
        result = rank_clip_candidates(
            self.sample(), min_duration=15, max_duration=60,
            semantic_judge=judge,
        )
        self.assertTrue(result)
        self.assertEqual(result[0].scoring_mode, "hybrid")
        self.assertIn("clear setup and payoff", result[0].semantic_reason)

    def test_judge_failure_falls_back_without_claiming_ai(self):
        def broken(text, start, end):
            raise RuntimeError("provider offline")
        result = rank_clip_candidates(
            self.sample(), min_duration=15, max_duration=60,
            semantic_judge=broken,
        )
        self.assertTrue(result)
        self.assertEqual(result[0].scoring_mode, "heuristic")
        self.assertTrue(any("semantic judge unavailable" in r for r in result[0].reasons))


if __name__ == "__main__":
    unittest.main()
