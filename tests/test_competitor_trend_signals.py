import unittest

from denza.research import attach_competitor_signals


class CompetitorTrendSignalTests(unittest.TestCase):
    def test_attaches_above_usual_public_video_matches_with_explanation(self):
        candidates = [
            {"title": "AI video editing tools for creators", "summary": "New creator workflow", "url": "https://news.example/ai"},
            {"title": "Garden planting calendar", "summary": "Seasonal gardening guide", "url": "https://news.example/garden"},
        ]
        baselines = [{
            "baseline_ready": True,
            "channel_id": "UC" + "a" * 22,
            "channel": {"title": "Creator Channel"},
            "videos": [
                {"title": "AI video editing tools creators need", "url": "https://youtube.com/watch?v=abcdefghijk",
                 "above_usual": True, "usual_multiplier": 2.1},
                {"title": "AI video editing tools creators need", "url": "https://youtube.com/watch?v=lmnopqrstuv",
                 "above_usual": False, "usual_multiplier": 0.8},
            ],
        }]
        result = attach_competitor_signals(candidates, baselines)
        self.assertEqual(result[0]["competitor_trend_signal_count"], 1)
        self.assertEqual(result[0]["competitor_trend_signals"][0]["channel"], "Creator Channel")
        self.assertEqual(result[0]["competitor_trend_signals"][0]["usual_multiplier"], 2.1)
        self.assertIn("AI", result[0]["competitor_trend_signals"][0]["shared_terms"])
        self.assertEqual(result[1]["competitor_trend_signal_count"], 0)
        self.assertIn("directional evidence", result[0]["competitor_signal_basis"])

    def test_ignores_unready_channels_and_short_or_unrelated_titles(self):
        candidates = [{"title": "AI", "summary": "tools", "url": "https://news.example/a"}]
        baselines = [
            {"baseline_ready": False, "videos": [{"title": "AI tools", "above_usual": True}]},
            {"baseline_ready": True, "videos": [{"title": "AI", "above_usual": True}]},
        ]
        result = attach_competitor_signals(candidates, baselines)
        self.assertEqual(result[0]["competitor_trend_signal_count"], 0)

    def test_does_not_mutate_candidate_or_baseline(self):
        candidate = {"title": "AI creator tools", "url": "https://news.example/a"}
        baseline = {"baseline_ready": True, "videos": []}
        result = attach_competitor_signals([candidate], [baseline])
        self.assertNotIn("competitor_trend_signals", candidate)
        self.assertEqual(result[0]["competitor_trend_signals"], [])

    def test_rejects_non_list_inputs(self):
        with self.assertRaises(ValueError):
            attach_competitor_signals({}, [])
        with self.assertRaises(ValueError):
            attach_competitor_signals([], {})


if __name__ == "__main__":
    unittest.main()
