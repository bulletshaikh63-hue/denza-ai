import unittest

from denza.carousel import CarouselDraftError, generate_carousel_draft


class GenerateCarouselDraftTests(unittest.TestCase):
    def setUp(self):
        self.slides = [
            {"title": f"Slide {i}", "body": f"Fresh explanation for slide {i}."}
            for i in range(1, 7)
        ]

    def test_uses_configured_provider_and_returns_approval_draft(self):
        calls = []
        def provider(system, user, **kwargs):
            calls.append((system, user, kwargs))
            return {"slides": self.slides}, "gemini"
        draft, name = generate_carousel_draft(
            "Science basics", language="english", provider_call=provider
        )
        self.assertEqual(name, "gemini")
        self.assertEqual(draft.status, "approval_required")
        self.assertEqual(len(draft.slides), 6)
        self.assertIn("Language: english", calls[0][1])

    def test_rejects_invalid_options_before_provider_call(self):
        calls = []
        def provider(*args, **kwargs):
            calls.append(True)
            return {"slides": self.slides}, "gemini"
        for kwargs in ({"slide_count": 2}, {"slide_count": True}, {"language": ["hindi"]}):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(CarouselDraftError):
                    generate_carousel_draft("Topic", provider_call=provider, **kwargs)
        self.assertEqual(calls, [])

    def test_rejects_invalid_topic_before_provider_call(self):
        calls = []
        def provider(*args, **kwargs):
            calls.append(True)
            return {"slides": self.slides}, "gemini"
        for topic in (None, 123, "", " " * 3, "x" * 501, "bad\\x00topic"):
            with self.subTest(topic=repr(topic)):
                with self.assertRaises(CarouselDraftError):
                    generate_carousel_draft(topic, provider_call=provider)
        self.assertEqual(calls, [])

    def test_trims_topic_before_provider_and_draft_storage(self):
        seen = []
        def provider(system, user, **kwargs):
            seen.append(user)
            return {"slides": self.slides}, "gemini"
        draft, _ = generate_carousel_draft("  Science basics  ", provider_call=provider)
        self.assertIn("Topic: Science basics", seen[0])
        self.assertEqual(draft.topic, "Science basics")

    def test_fails_closed_when_provider_is_unavailable_or_unverified(self):
        with self.assertRaises(CarouselDraftError):
            generate_carousel_draft(
                "Topic", provider_call=lambda *_args, **_kwargs: (None, "fallback")
            )
        with self.assertRaises(CarouselDraftError):
            generate_carousel_draft(
                "Topic", provider_call=lambda *_args, **_kwargs: ({"slides": self.slides}, "unknown")
            )


if __name__ == "__main__":
    unittest.main()
