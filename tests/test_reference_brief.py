import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from denza.reference_brief import ReferenceObservation, build_original_brief


class ReferenceBriefTests(unittest.TestCase):
    def test_builds_original_brief_from_high_level_observations(self):
        observation = ReferenceObservation(
            source_label="authorized reference",
            topic="creator productivity",
            opening_pattern="question-led",
            story_beats=("problem", "explanation", "takeaway"),
            visual_style="minimal captions",
            pacing="quick but readable",
        )
        brief = build_original_brief(
            observation,
            own_topic="safe password habits",
            audience="new creators",
            brand_voice="friendly and factual",
        )
        self.assertIn("safe password habits", brief.working_title)
        self.assertEqual(len(brief.beat_outline), 4)
        self.assertIn("Do not copy", brief.originality_note)
        self.assertIn("new hook", brief.hook_direction)

    def test_rejects_missing_topic_or_audience(self):
        observation = ReferenceObservation("ref", "topic", "question", ())
        with self.assertRaises(ValueError):
            build_original_brief(observation, own_topic="", audience="creators")
        with self.assertRaises(ValueError):
            build_original_brief(observation, own_topic="topic", audience=" ")


if __name__ == "__main__":
    unittest.main()
