import unittest
from denza.research import rank_research_candidates


class ResearchRankingTests(unittest.TestCase):
    def test_ranks_relevant_recent_source_above_unrelated(self):
        rows = [
            {"title": "New AI creator workflow", "summary": "AI video tools for creators", "url": "https://news.example/a", "published": "2026-12-31T10:00:00+00:00"},
            {"title": "Weather report", "summary": "Regional forecast", "url": "https://news.example/b", "published": "2026-12-31T10:00:00+00:00"},
        ]
        result = rank_research_candidates(rows, "AI creator tools")
        self.assertEqual(result[0]["url"], rows[0]["url"])
        self.assertIn("score_basis", result[0])

    def test_deduplicates_urls_and_rejects_empty_titles(self):
        rows = [{"title": "Topic", "url": "https://news.example/a"}, {"title": "Topic duplicate", "url": "https://news.example/a"}, {"title": "", "url": "https://news.example/b"}]
        self.assertEqual(len(rank_research_candidates(rows, "topic")), 1)

    def test_limit_is_bounded(self):
        with self.assertRaises(ValueError):
            rank_research_candidates([], "AI", 0)


if __name__ == "__main__":
    unittest.main()
