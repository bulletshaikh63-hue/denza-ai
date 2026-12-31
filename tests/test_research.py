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

    def test_rejects_non_integer_limits_and_non_text_niche(self):
        for limit in (True, 1.5, "10", 0, 51):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                rank_research_candidates([], "AI", limit)
        with self.assertRaises(ValueError):
            rank_research_candidates([], 42)

    def test_rejects_unsafe_or_malformed_source_urls(self):
        rows = [
            {"title": "Script", "url": "javascript:alert(1)"},
            {"title": "Local file", "url": "file:///etc/passwd"},
            {"title": "Credentials", "url": "https://user:pass@news.example/story"},
            {"title": "Bad port", "url": "https://news.example:99999/story"},
            {"title": "Control", "url": "https://news.example/story\\nnext"},
            {"title": "Valid", "url": "https://news.example/story"},
        ]
        result = rank_research_candidates(rows, "news")
        self.assertEqual([item["title"] for item in result], ["Valid"])

    def test_limit_is_bounded(self):
        with self.assertRaises(ValueError):
            rank_research_candidates([], "AI", 0)


if __name__ == "__main__":
    unittest.main()
