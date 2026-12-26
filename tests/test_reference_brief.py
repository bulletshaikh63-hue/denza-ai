import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza.reference_brief import ReferenceObservation, build_original_brief


class ReferenceBriefTests(unittest.TestCase):
    def test_builds_original_brief_from_high_level_observations(self):
        observation = ReferenceObservation(
            source_label="authorized reference", topic="creator productivity",
            opening_pattern="question-led", story_beats=("problem", "explanation", "takeaway"),
            visual_style="minimal captions", pacing="quick but readable")
        brief = build_original_brief(observation, own_topic="safe password habits",
            audience="new creators", brand_voice="friendly and factual")
        self.assertIn("safe password habits", brief.working_title)
        self.assertEqual(len(brief.beat_outline), 4)
        self.assertIn("Do not copy", brief.originality_note)
        self.assertIn("new hook", brief.hook_direction)
        self.assertNotIn("problem", " ".join(brief.beat_outline))

    def test_maps_high_level_cta_types_to_original_directions(self):
        expected = {
            "comment": "share an original question",
            "save": "saving the practical takeaway",
            "try": "try the safe, practical next step",
            "follow": "follow for more original lessons",
            "visit": "creator's own relevant resource",
        }
        for cta_type, phrase in expected.items():
            with self.subTest(cta_type=cta_type):
                observation = ReferenceObservation(
                    "ref", "topic", "question", (), call_to_action_type=cta_type.upper()
                )
                brief = build_original_brief(
                    observation, own_topic="digital safety", audience="students"
                )
                self.assertIn(phrase, brief.call_to_action)

    def test_rejects_unknown_cta_type(self):
        observation = ReferenceObservation(
            "ref", "topic", "question", (), call_to_action_type="copy this creator"
        )
        with self.assertRaises(ValueError):
            build_original_brief(observation, own_topic="topic", audience="audience")

    def test_rejects_missing_topic_or_audience(self):
        observation = ReferenceObservation("ref", "topic", "question", ())
        with self.assertRaises(ValueError):
            build_original_brief(observation, own_topic="", audience="creators")
        with self.assertRaises(ValueError):
            build_original_brief(observation, own_topic="topic", audience=" ")

    def test_rejects_malformed_observation_fields(self):
        bad = ReferenceObservation("ref", "topic", None, None)
        with self.assertRaises(ValueError):
            build_original_brief(bad, own_topic="topic", audience="audience")
        bad_beats = ReferenceObservation("ref", "topic", "question", ("ok", 123))
        with self.assertRaises(ValueError):
            build_original_brief(bad_beats, own_topic="topic", audience="audience")

    def test_rejects_oversized_observation_text_and_beat_lists(self):
        too_long = ReferenceObservation("ref", "topic", "x" * 501, ())
        with self.assertRaises(ValueError):
            build_original_brief(too_long, own_topic="topic", audience="audience")
        too_many = ReferenceObservation("ref", "topic", "question", tuple("beat" for _ in range(13)))
        with self.assertRaises(ValueError):
            build_original_brief(too_many, own_topic="topic", audience="audience")
        oversized_metadata = ReferenceObservation("x" * 161, "topic", "question", ())
        with self.assertRaises(ValueError):
            build_original_brief(oversized_metadata, own_topic="topic", audience="audience")
        oversized_topic = ReferenceObservation("ref", "x" * 301, "question", ())
        with self.assertRaises(ValueError):
            build_original_brief(oversized_topic, own_topic="topic", audience="audience")

    def test_rejects_control_characters_in_observation_text(self):
        observation = ReferenceObservation("ref", "topic\\x00injected", "question", ())
        with self.assertRaises(ValueError):
            build_original_brief(observation, own_topic="topic", audience="audience")


if __name__ == "__main__":
    unittest.main()
