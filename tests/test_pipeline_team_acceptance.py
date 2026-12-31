import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza import pipeline


SCRIPT = {
    "topic": "Acceptance topic",
    "headline": "A useful acceptance hook",
    "hook": "A useful hook with context",
    "scenes": [{"narration": "Explain the topic clearly."}],
    "caption": "A factual caption.",
    "hashtags": ["AI"],
}


class TeamPipelineAcceptanceTests(unittest.TestCase):
    def _run_patches(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        queue = []
        state = {"approval_streak": 0}
        brain = {"team_mode_enabled": True, "mode": "auto", "daily_post_limit": 4,
                 "auto_post_youtube": False, "auto_post_instagram": False}
        patches = {
            "root_dir": patch("denza.pipeline.root_dir", return_value=Path(temp.name)),
            "load_brain": patch("denza.pipeline.load_brain", return_value=brain),
            "load_state": patch("denza.pipeline.load_state", return_value=state),
            "load_queue": patch("denza.pipeline.load_queue", return_value=queue),
            "load_history": patch("denza.pipeline.load_history", return_value=[]),
            "pick_topic": patch("denza.pipeline._pick_topic", return_value={"title": "Acceptance topic", "kind": "brief"}),
            "save_queue": patch("denza.pipeline.save_queue"),
            "save_state": patch("denza.pipeline.save_state"),
            "save_history": patch("denza.pipeline.save_history"),
            "sync_dashboard": patch("denza.pipeline.sync_dashboard"),
            "approval_message": patch("denza.pipeline.telegram.send_approval_request"),
            "upload": patch("denza.pipeline.publish.upload_release_asset"),
            "render": patch("denza.pipeline.render_reel", return_value={
                "video_path": str(Path(temp.name) / "output" / "placeholder" / "reel.mp4"),
                "duration_sec": 30, "resolution": "720x1280", "size_mb": 1,
                "cover_path": str(Path(temp.name) / "cover.jpg"),
            }),
            "sanitize": patch("denza.pipeline.sanitize_script", side_effect=lambda script, brain: script),
            "qc": patch("denza.pipeline.evaluate_script", return_value={"passed": True, "score": 95, "checks": []}),
            "publish_now": patch("denza.pipeline.publish_job_now", return_value=([], "approved", "Approved; no social provider configured.")),
        }
        mocks = {name: p.start() for name, p in patches.items()}
        self.addCleanup(lambda: [p.stop() for p in reversed(list(patches.values()))])
        return mocks, queue, state

    @staticmethod
    def _provider(decision):
        calls = []

        def complete(system, user, temperature=0.35, max_tokens=2600):
            calls.append(system)
            if system.startswith("Review safety"):
                return {"decision": "approve", "evidence": "Safety and factuality reviewed"}, "test-gemini"
            if system.startswith("Review hook"):
                return {"decision": decision, "evidence": "Editorial quality reviewed"}, "test-groq"
            if system.startswith("Write an original") or system.startswith("Edit the creator"):
                return {"status": "ok", "script": SCRIPT}, "test-gemini"
            if system.startswith("Prepare delivery"):
                return {"status": "ok", "approval_required": True, "platforms": ["instagram"]}, "test-groq"
            return {"status": "ok", "key_points": ["grounded point"], "story_beats": ["context"]}, "test-gemini"

        return complete, calls

    def _run_with_provider(self, decision):
        mocks, queue, state = self._run_patches()
        complete, calls = self._provider(decision)
        provider_patch = patch("denza.team_runtime.complete_json", side_effect=complete)
        provider_patch.start()
        self.addCleanup(provider_patch.stop)
        jobs = pipeline.run_pipeline(count=1, topic_override="Acceptance topic")
        return jobs, mocks, calls, queue, state

    def test_topic_runs_five_agents_two_judges_then_human_approval_then_render(self):
        jobs, mocks, calls, queue, state = self._run_with_provider("approve")
        self.assertEqual(len(calls), 7)
        self.assertEqual(jobs[0]["status"], "awaiting_approval")
        self.assertEqual(jobs[0]["mode"], "approve")
        self.assertEqual(jobs[0]["team_review"]["judge_results"]["sentinel"]["decision"], "approve")
        self.assertEqual(jobs[0]["team_review"]["judge_results"]["oracle"]["decision"], "approve")
        self.assertEqual(len(jobs[0]["team_review"]["agent_results"]), 5)
        self.assertTrue(jobs[0]["team_review"]["human_approval_required"])
        self.assertFalse(jobs[0]["team_review"]["published"])
        self.assertFalse(jobs[0]["rendered"])
        mocks["render"].assert_not_called()
        mocks["publish_now"].assert_not_called()
        mocks["upload"].assert_not_called()
        mocks["approval_message"].assert_called_once()

        result = pipeline.handle_control("approve", jobs[0]["id"])
        self.assertIn("Approved", result)
        mocks["render"].assert_called_once()
        mocks["publish_now"].assert_called_once()
        mocks["upload"].assert_not_called()
        self.assertTrue(jobs[0]["rendered"])
        self.assertEqual(jobs[0]["status"], "approved")
        self.assertEqual(state["approval_streak"], 1)

    def test_rejected_judge_evidence_persists_and_render_publish_are_blocked(self):
        jobs, mocks, calls, queue, state = self._run_with_provider("reject")
        self.assertEqual(len(calls), 7)
        self.assertEqual(jobs[0]["status"], "rejected")
        self.assertEqual(jobs[0]["team_review"]["team_status"], "rejected_by_judge")
        self.assertEqual(jobs[0]["team_review"]["judge_results"]["oracle"]["decision"], "reject")
        self.assertEqual(len(jobs[0]["team_review"]["agent_results"]), 5)
        self.assertTrue(jobs[0]["team_review"]["human_approval_required"])
        self.assertFalse(jobs[0]["team_review"]["published"])
        mocks["render"].assert_not_called()
        mocks["publish_now"].assert_not_called()
        mocks["upload"].assert_not_called()
        self.assertEqual(state["approval_streak"], 0)


if __name__ == "__main__":
    unittest.main()
