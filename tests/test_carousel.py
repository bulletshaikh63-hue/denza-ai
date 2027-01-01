import unittest

from denza.carousel import CarouselDraftError, create_carousel_draft, generate_carousel_draft


class CarouselDraftTests(unittest.TestCase):
    def setUp(self):
        self.slides = [
            {"title": f"Slide {index}", "body": f"Original explanation for point {index}.",
             "visual_hint": f"Simple illustration of point {index}"}
            for index in range(1, 7)
        ]

    def test_creates_editable_approval_required_draft(self):
        calls = []
        def generator(topic, count):
            calls.append((topic, count))
            return self.slides
        draft = create_carousel_draft("How solar panels work", generator=generator)
        self.assertEqual(calls, [("How solar panels work", 6)])
        self.assertEqual(len(draft.slides), 6)
        self.assertEqual(draft.status, "approval_required")
        self.assertEqual(draft.generation_mode, "provider")
        self.assertEqual(draft.slides[0].title, "Slide 1")

    def test_rejects_invalid_topic_and_slide_count(self):
        for topic in ("", "x" * 501, 123):
            with self.subTest(topic=topic):
                with self.assertRaises(CarouselDraftError):
                    create_carousel_draft(topic, generator=lambda *_: self.slides)
        for count in (True, 2, 11, 3.5, "6"):
            with self.subTest(count=count):
                with self.assertRaises(CarouselDraftError):
                    create_carousel_draft("Topic", generator=lambda *_: self.slides, slide_count=count)

    def test_rejects_wrong_provider_shape_or_slide_count(self):
        for result in ("not json", {"title": "single"}, self.slides[:5]):
            with self.subTest(result=result):
                with self.assertRaises(CarouselDraftError):
                    create_carousel_draft("Topic", generator=lambda *_: result)

    def test_rejects_malformed_or_duplicate_slide_content(self):
        malformed = list(self.slides)
        malformed[2] = {"title": "", "body": "body"}
        with self.assertRaises(CarouselDraftError):
            create_carousel_draft("Topic", generator=lambda *_: malformed)
        duplicate = list(self.slides)
        duplicate[1] = dict(duplicate[1], title=duplicate[0]["title"])
        with self.assertRaises(CarouselDraftError):
            create_carousel_draft("Topic", generator=lambda *_: duplicate)

    def test_provider_failure_is_reported_without_fabricating_copy(self):
        def fail(*_):
            raise RuntimeError("provider offline")
        with self.assertRaises(CarouselDraftError):
            create_carousel_draft("Topic", generator=fail)

    def test_rejects_control_characters_and_excessive_total_copy(self):
        malformed = list(self.slides)
        malformed[0] = dict(malformed[0], title="Bad\x00title")
        with self.assertRaises(CarouselDraftError):
            create_carousel_draft("Topic", generator=lambda *_: malformed)
        long_copy = [
            {"title": f"Slide {i}", "body": "x" * 400, "visual_hint": "y" * 200}
            for i in range(1, 11)
        ]
        with self.assertRaises(CarouselDraftError):
            create_carousel_draft("Topic", generator=lambda *_: long_copy, slide_count=10)


    def test_provider_receives_analysis_brief_style_and_caption_preferences(self):
        captured = {}
        def provider(system, user, temperature=0.35, max_tokens=2600):
            captured["user"] = user
            return {"slides": self.slides}, "gemini"
        draft, provider_name = generate_carousel_draft(
            "Solar energy basics", analysis_brief="Audience is new learners.",
            style_preset="minimal", caption_style="concise", provider_call=provider,
        )
        self.assertEqual(provider_name, "gemini")
        self.assertEqual(draft.status, "approval_required")
        self.assertIn("Audience is new learners.", captured["user"])
        self.assertIn("Style preset: minimal", captured["user"])
        self.assertIn("Caption style: concise", captured["user"])

    def test_provider_preferences_are_validated(self):
        with self.assertRaises(CarouselDraftError):
            generate_carousel_draft("Topic", style_preset="copycat", provider_call=lambda *_a, **_k: ({}, "gemini"))
        with self.assertRaises(CarouselDraftError):
            generate_carousel_draft("Topic", caption_style="viral", provider_call=lambda *_a, **_k: ({}, "gemini"))
        with self.assertRaises(CarouselDraftError):
            generate_carousel_draft("Topic", analysis_brief="x" * 1201, provider_call=lambda *_a, **_k: ({}, "gemini"))

if __name__ == "__main__":
    unittest.main()
