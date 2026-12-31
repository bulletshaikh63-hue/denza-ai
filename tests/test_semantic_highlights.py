import unittest
from unittest.mock import patch
from denza.long_video import ClipWindow, TranscriptSegment
from denza.semantic_highlights import rank_semantic_highlights


class SemanticHighlightTests(unittest.TestCase):
    def test_uses_llm_scores_when_complete(self):
        windows = [ClipWindow(0, 20, 2.0, "A"), ClipWindow(30, 50, 4.0, "B")]
        transcript = [TranscriptSegment(0, 10, "Intro"), TranscriptSegment(30, 45, "Useful explanation")]
        with patch("denza.semantic_highlights.complete_json", return_value=(
            {"scores":[{"index":0,"score":3.0,"reason":"Weak intro"},{"index":1,"score":9.0,"reason":"Clear payoff"}]}, "gemini"
        )):
            result = rank_semantic_highlights(windows, transcript)
        self.assertEqual(result["provider"], "gemini")
        self.assertEqual(result["windows"][0].title, "B")
        self.assertEqual(result["windows"][0].score, 9.0)

    def test_invalid_or_duplicate_provider_scores_fall_back_to_heuristic(self):
        windows = [ClipWindow(0, 20, 2.0, "A"), ClipWindow(30, 50, 4.0, "B")]
        invalid_payloads = [
            {"scores": [{"index": 0.5, "score": 9}, {"index": 1, "score": 8}]},
            {"scores": [{"index": "0", "score": 9}, {"index": 1, "score": 8}]},
            {"scores": [{"index": 0, "score": "9"}, {"index": 1, "score": 8}]},
            {"scores": [{"index": 0, "score": 9}, {"index": 0, "score": 8}]},
            {"scores": [{"index": 0, "score": float("nan")}, {"index": 1, "score": 8}]},
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload), patch(
                "denza.semantic_highlights.complete_json", return_value=(payload, "gemini")
            ):
                result = rank_semantic_highlights(windows, [])
                self.assertEqual(result["provider"], "heuristic")
                self.assertEqual(result["windows"][0].title, "B")

    def test_falls_back_transparently_when_provider_unavailable(self):
        windows = [ClipWindow(0, 20, 2.0, "A"), ClipWindow(30, 50, 4.0, "B")]
        with patch("denza.semantic_highlights.complete_json", return_value=(None, "fallback")):
            result = rank_semantic_highlights(windows, [])
        self.assertEqual(result["provider"], "heuristic")
        self.assertEqual(result["windows"][0].title, "B")
        self.assertIn("fallback score", result["reasons"][0])


if __name__ == "__main__":
    unittest.main()
