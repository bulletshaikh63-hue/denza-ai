import unittest

from denza.sources import evergreen_candidate, fetch_candidates, fetch_og_image


class SourceInputBoundaryTests(unittest.TestCase):
    def test_rejects_invalid_candidate_limits(self):
        for limit in (0, -1, 101, True, 1.5, "10"):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                fetch_candidates({}, {}, limit=limit)

    def test_rejects_non_object_brain_configuration(self):
        with self.assertRaises(ValueError):
            fetch_candidates([], {}, limit=1)

    def test_evergreen_candidate_handles_malformed_optional_state(self):
        result = evergreen_candidate(None, None)
        self.assertEqual(result["kind"], "evergreen")
        self.assertEqual(result["source_name"], "Evergreen")
        self.assertTrue(result["title"])

    def test_evergreen_candidate_bounds_niche_and_accepts_state(self):
        result = evergreen_candidate(
            {"niche": "  Practical AI  "},
            {"seen_titles": ["old title"]},
            index=2,
        )
        self.assertIn("Practical AI", result["title"])

    def test_evergreen_candidate_rejects_invalid_index(self):
        for index in (-1, True, 1.5, "2"):
            with self.subTest(index=index), self.assertRaises(ValueError):
                evergreen_candidate({}, {}, index=index)

    def test_open_graph_lookup_ignores_empty_or_non_string_input(self):
        for value in ("", "  ", None, 123):
            with self.subTest(value=value):
                self.assertEqual(fetch_og_image(value), "")


if __name__ == "__main__":
    unittest.main()
