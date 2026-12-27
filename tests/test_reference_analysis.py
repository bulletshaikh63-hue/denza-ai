import unittest

from denza.reference_analysis import ReferenceAnalysisError, analyze_reference_reel


class ReferenceReelAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.reference = {
            "title": "A short science explainer",
            "description": "A creator introduces a science topic using a visual demonstration.",
            "duration_seconds": 42,
            "format": "vertical",
            "transcript_excerpt": "The creator introduces the question and then demonstrates the idea.",
        }
        self.result = {
            "topic": "Everyday science made understandable",
            "hook_type": "Curiosity-led question",
            "pacing_notes": "Move from a quick opening to a clear demonstration, then pause for the takeaway.",
            "structure": ["Open with a question", "Show the concept", "Explain the result", "Close with a takeaway"],
            "format": "Vertical, close framing with readable captions",
            "original_brief": "Create a new explainer using a different example, fresh narration, and independently designed visuals.",
        }

    def test_returns_original_approval_required_analysis(self):
        seen = []
        def analyzer(reference):
            seen.append(reference)
            return self.result
        analysis = analyze_reference_reel(self.reference, authorized=True, analyzer=analyzer)
        self.assertEqual(analysis.topic, self.result["topic"])
        self.assertEqual(len(analysis.structure), 4)
        self.assertEqual(analysis.status, "approval_required")
        self.assertEqual(seen[0]["duration_seconds"], 42.0)

    def test_requires_literal_authorization(self):
        for value in (False, None, 1, "true"):
            with self.subTest(value=value):
                with self.assertRaises(PermissionError):
                    analyze_reference_reel(self.reference, authorized=value, analyzer=lambda _: self.result)

    def test_rejects_invalid_metadata(self):
        cases = [
            {"title": "", "duration_seconds": 10},
            dict(self.reference, duration_seconds=True),
            dict(self.reference, duration_seconds=float("nan")),
            dict(self.reference, duration_seconds=1801),
            dict(self.reference, format="private-feed"),
            dict(self.reference, format=["vertical"]),
            dict(self.reference, transcript_excerpt="x" * 5001),
        ]
        for reference in cases:
            with self.subTest(reference=reference):
                with self.assertRaises(ReferenceAnalysisError):
                    analyze_reference_reel(reference, authorized=True, analyzer=lambda _: self.result)

    def test_rejects_provider_failure_and_malformed_output(self):
        def fail(_):
            raise RuntimeError("offline")
        with self.assertRaises(ReferenceAnalysisError):
            analyze_reference_reel(self.reference, authorized=True, analyzer=fail)
        with self.assertRaises(ReferenceAnalysisError):
            analyze_reference_reel(self.reference, authorized=True, analyzer=lambda _: "not an object")

    def test_rejects_verbatim_source_sentence_reuse(self):
        copied = dict(self.result, original_brief=self.reference["description"])
        with self.assertRaises(ReferenceAnalysisError):
            analyze_reference_reel(self.reference, authorized=True, analyzer=lambda _: copied)

    def test_rejects_bad_structure_and_missing_brief(self):
        for invalid in ([], ["one"], ["one", "two"] * 5, "not a list"):
            with self.subTest(invalid=invalid):
                bad = dict(self.result, structure=invalid)
                with self.assertRaises(ReferenceAnalysisError):
                    analyze_reference_reel(self.reference, authorized=True, analyzer=lambda _: bad)
        bad = dict(self.result, original_brief="too short")
        with self.assertRaises(ReferenceAnalysisError):
            analyze_reference_reel(self.reference, authorized=True, analyzer=lambda _: bad)


if __name__ == "__main__":
    unittest.main()
