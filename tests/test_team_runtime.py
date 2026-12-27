import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza.team_runtime import run_team_for_script


VALID_SCRIPT = {
    "topic": "A practical AI update",
    "headline": "A useful AI update",
    "hook": "Here is a practical AI update for creators today",
    "scenes": [
        {"narration": "First useful point with clear context.", "visual_query": "technology", "on_screen": "POINT ONE"},
        {"narration": "Second useful point with a practical example.", "visual_query": "creator working", "on_screen": "POINT TWO"},
        {"narration": "Third useful point and what to check next.", "visual_query": "phone screen", "on_screen": "NEXT STEP"},
    ],
    "caption": "A practical explanation without unsupported claims.",
    "hashtags": ["ai", "creators"],
    "sources": [],
}


class DenzaTeamRuntimeTests(unittest.TestCase):
    def payload(self, decision="approve"):
        def response(system, user, temperature=0.35, max_tokens=2600):
            if "decision ('approve'|'revise'|'reject')" in system:
                role = "sentinel" if "safety, factuality" in system else "oracle"
                return {"decision": decision, "evidence": role + " checked"}, "gemini"
            if "Write an original short-form" in system or "Edit the creator script" in system:
                return {"status": "ok", "script": VALID_SCRIPT}, "groq"
            return {"status": "ok", "summary": "stage completed"}, "gemini"
        return response

    @patch("denza.team_runtime.complete_json")
    def test_seven_role_calls_return_editor_script_and_review_metadata(self, complete):
        complete.side_effect = self.payload()
        script, meta = run_team_for_script(
            {"title": "A practical AI update", "summary": "Brief"}, {"niche": "AI"}, []
        )
        self.assertEqual(script, VALID_SCRIPT)
        self.assertEqual(meta["team_status"], "ready_for_human_approval")
        self.assertEqual(len(meta["provider_calls"]), 7)
        self.assertEqual(meta["provider_calls"].count("groq"), 2)
        self.assertTrue(meta["human_approval_required"])
        self.assertFalse(meta["published"])

    @patch("denza.team_runtime.complete_json")
    def test_rejected_judge_blocks_script_return(self, complete):
        complete.side_effect = self.payload(decision="reject")
        with self.assertRaisesRegex(RuntimeError, "rejected_by_judge"):
            run_team_for_script({"title": "Topic"}, {"niche": "AI"}, [])

    @patch("denza.team_runtime.complete_json")
    def test_missing_model_provider_fails_closed(self, complete):
        complete.return_value = (None, "fallback")
        with self.assertRaisesRegex(RuntimeError, "No configured LLM provider"):
            run_team_for_script({"title": "Topic"}, {"niche": "AI"}, [])


if __name__ == "__main__":
    unittest.main()
