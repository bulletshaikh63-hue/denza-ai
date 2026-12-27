import unittest

from denza.carousel import CarouselDraft, CarouselSlide
from denza.carousel_qc import CarouselQCError, evaluate_carousel_draft


class CarouselQualityGateTests(unittest.TestCase):
    def make_draft(self, bodies=None):
        bodies = bodies or [
            "Explain the first useful point clearly.",
            "Show a second practical example here.",
            "Finish with one helpful takeaway.",
        ]
        return CarouselDraft(
            topic="Useful topic",
            slides=tuple(
                CarouselSlide(f"Slide {index}", body)
                for index, body in enumerate(bodies, start=1)
            ),
        )

    def test_valid_copy_passes_but_remains_unpublishable(self):
        result = evaluate_carousel_draft(self.make_draft())
        self.assertTrue(result["passed"])
        self.assertFalse(result["publishable"])
        self.assertTrue(result["manual_fact_check_required"])
        self.assertEqual(result["status"], "approval_required")

    def test_rejects_guarantee_and_configured_banned_words(self):
        draft = self.make_draft([
            "This guaranteed method works for everyone.",
            "Explain a useful point with clear examples.",
            "Finish with one helpful takeaway.",
        ])
        result = evaluate_carousel_draft(draft, banned_words=["guaranteed"])
        self.assertFalse(result["passed"])
        self.assertFalse(result["publishable"])

    def test_rejects_repeated_and_unreadable_slide_bodies(self):
        repeated = self.make_draft([
            "This is the same slide body.",
            "This is the same slide body.",
            "Finish with one helpful takeaway.",
        ])
        result = evaluate_carousel_draft(repeated)
        self.assertFalse(result["passed"])
        self.assertTrue(any("repetition" in item["name"] for item in result["checks"]))

        short = self.make_draft(["Too short.", "Explain a useful point with examples.", "Finish with a takeaway here."])
        self.assertFalse(evaluate_carousel_draft(short)["passed"])

    def test_rejects_invalid_banned_word_configuration(self):
        for invalid in ("guaranteed", [""], [123]):
            with self.subTest(invalid=invalid):
                with self.assertRaises(CarouselQCError):
                    evaluate_carousel_draft(self.make_draft(), banned_words=invalid)


if __name__ == "__main__":
    unittest.main()
