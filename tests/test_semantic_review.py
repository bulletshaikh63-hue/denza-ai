import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza.semantic_review import make_semantic_judge


class SemanticReviewTests(unittest.TestCase):
    def test_injected_provider_returns_bounded_score_and_reason(self):
        seen = {}
        def provider(payload):
            seen.update(payload)
            return {"score": 120, "reason": "clear arc"}
        score, reason = make_semantic_judge(provider)("A story.", 1, 5)
        self.assertEqual(score, 100)
        self.assertEqual(reason, "clear arc")
        self.assertEqual(seen["start_seconds"], 1.0)

    def test_invalid_provider_response_fails_closed(self):
        judge = make_semantic_judge(lambda _payload: {"score":"high"})
        with self.assertRaises(ValueError):
            judge("words", 0, 2)

    def test_non_finite_and_boolean_scores_fail_closed(self):
        for value in (float("nan"), float("inf"), True):
            with self.subTest(value=value):
                judge = make_semantic_judge(lambda _payload, v=value: {"score":v})
                with self.assertRaises(ValueError):
                    judge("words", 0, 2)

    def test_invalid_clip_range_fails_before_provider_call(self):
        called = []
        judge = make_semantic_judge(lambda payload: called.append(payload) or {"score":50})
        with self.assertRaises(ValueError):
            judge("words", 5, 5)
        self.assertEqual(called, [])

    def test_no_provider_is_not_silently_mocked(self):
        with self.assertRaises(TypeError):
            make_semantic_judge(None)


if __name__ == "__main__":
    unittest.main()
