import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from denza.team_runtime import run_team_for_script


SCRIPT = {
    "topic": "AI basics",
    "headline": "AI ko simple samjho",
    "hook": "AI kaam kaise karta hai, simple example dekho",
    "scenes": [
        {"narration": "Pehle data se patterns seekhta hai."},
        {"narration": "Phir naye input par prediction karta hai."},
        {"narration": "Isliye output ko verify karna zaroori hai."},
    ],
    "caption": "AI ko samajhne ka simple tareeka.",
    "hashtags": ["AI", "Technology"],
}


class TeamRuntimeTests(unittest.TestCase):
    def test_all_seven_roles_run_and_both_judges_must_approve(self):
        calls = []

        def fake_complete(system, user, temperature=0.7, max_tokens=2200):
            calls.append(system)
            if system.startswith("Independently review"):
                return {"decision": "approve", "evidence": "Review passed", "required_changes": []}, "mock"
            if system.startswith("Edit the creator"):
                return {"status": "ok", "script": SCRIPT}, "mock"
            if system.startswith("Write an original"):
                return {"status": "ok", "script": SCRIPT}, "mock"
            if system.startswith("Prepare a platform"):
                return {"status": "ok", "platforms": ["instagram"], "approval_required": True}, "mock"
            return {"status": "ok", "topic": "AI basics", "key_points": ["patterns"]}, "mock"

        with patch("denza.team_runtime.complete_json", side_effect=fake_complete):
            script, meta = run_team_for_script(
                {"title": "AI basics"}, {"brand_name": "Denza"}, []
            )
        self.assertEqual(script["topic"], "AI basics")
        self.assertEqual(len(calls), 7)
        self.assertEqual(meta["team_status"], "ready_for_human_approval")
        self.assertTrue(meta["human_approval_required"])
        self.assertFalse(meta["published"])

    def test_reference_observations_are_converted_to_original_brief(self):
        seen_payloads = []

        def fake_complete(system, user, temperature=0.7, max_tokens=2200):
            seen_payloads.append(json.loads(user))
            if system.startswith("Independently review"):
                return {"decision": "approve", "evidence": "Passed"}, "mock"
            if system.startswith("Edit the creator") or system.startswith("Write an original"):
                return {"status": "ok", "script": SCRIPT}, "mock"
            if system.startswith("Prepare a platform"):
                return {"status": "ok", "platforms": ["instagram"], "approval_required": True}, "mock"
            return {"status": "ok"}, "mock"

        topic = {
            "title": "My own AI productivity tips",
            "reference_observation": {
                "source_url": "https://www.youtube.com/shorts/AbCdEf12345",
                "opening_pattern": "question-led",
                "story_beats": ["problem", "explanation", "takeaway"],
                "visual_style": "minimal captions",
                "pacing": "quick but readable",
            },
        }
        with patch("denza.team_runtime.complete_json", side_effect=fake_complete):
            run_team_for_script(topic, {"brand_name": "Denza", "niche": "creators"}, [])
        original = seen_payloads[0]["brief"]["original_reference_brief"]
        self.assertIn("My own AI productivity tips", original["working_title"])
        self.assertIn("Do not copy", original["originality_note"])
        self.assertEqual(original["source_url"], topic["reference_observation"]["source_url"])

    def test_invalid_reference_url_blocks_team_run(self):
        topic = {
            "title": "My topic",
            "reference_observation": {
                "source_url": "https://example.com/video",
                "opening_pattern": "question-led",
                "story_beats": [],
            },
        }
        with self.assertRaisesRegex(ValueError, "not an allowed public video platform"):
            run_team_for_script(topic, {"niche": "creators"}, [])

    def test_judge_reject_blocks_script(self):
        def fake_complete(system, user, temperature=0.7, max_tokens=2200):
            if system.startswith("Independently review"):
                decision = "reject" if "safety, factuality" in system else "approve"
                return {"decision": decision, "evidence": "Blocked"}, "mock"
            if system.startswith("Edit the creator") or system.startswith("Write an original"):
                return {"status": "ok", "script": SCRIPT}, "mock"
            return {"status": "ok"}, "mock"

        with patch("denza.team_runtime.complete_json", side_effect=fake_complete):
            with self.assertRaisesRegex(RuntimeError, "rejected_by_judge"):
                run_team_for_script({"title": "AI basics"}, {"brand_name": "Denza"}, [])


if __name__ == "__main__":
    unittest.main()
