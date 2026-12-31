import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza.team_runtime import run_team_for_script

SCRIPT = {"topic": "AI basics", "headline": "AI basics", "hook": "A useful hook",
          "scenes": [{"narration": "Explain the idea."}], "caption": "Learn more",
          "hashtags": ["AI"]}


class TeamRuntimeTests(unittest.TestCase):
    def test_seven_calls_and_human_gate(self):
        calls = []

        def fake(system, user, temperature=0.7, max_tokens=2200):
            calls.append(system)
            if system.startswith("Review ") or system.startswith("Independently"):
                return {"decision": "approve", "evidence": "passed"}, "mock"
            if system.startswith("Edit ") or system.startswith("Write "):
                return {"status": "ok", "script": SCRIPT}, "mock"
            if system.startswith("Prepare "):
                return {"status": "ok", "platforms": ["instagram"]}, "mock"
            return {"status": "ok", "key_points": ["patterns"]}, "mock"

        with patch("denza.team_runtime.complete_json", side_effect=fake):
            script, meta = run_team_for_script({"title": "AI basics"}, {"brand_name": "Denza"}, [])
        self.assertEqual(script["topic"], "AI basics")
        self.assertEqual(len(calls), 7)
        self.assertTrue(meta["human_approval_required"])
        self.assertFalse(meta["published"])


if __name__ == "__main__":
    unittest.main()
