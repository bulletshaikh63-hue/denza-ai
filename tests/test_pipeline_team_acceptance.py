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
        patches = {
            "root_dir": patch("denza.pipeline.root_dir", return_value=Path(temp.name)),
            "load_brain": patch("denza.pipeline.load_brain", return_value={"team_mode_enabled": True, "mode": "auto"}),
            "load_state": patch("denza.pipeline.load_state", return_value={}),
            "load_queue": patch("denza.pipeline.load_queue", return_value=[]),
            "load_history": patch("denza.pipeline.load_history", return_value=[]),
            "pick_topic": patch("denza.pipeline._pick_topic", return_value={"title": "Acceptance topic", "kind": "brief"}),
            "save_queue": patch("denza.pipeline.save_queue"),
            "save_state": patch("denza.pipeline.save_state"),
            "save_history": patch("denza.pipeline.save_history"),
            "sync_dashboard": patch("denza.pipeline.sync_dashboard"),
            "telegram_message": patch("denza.pipeline.telegram.send_message"),
            "telegram_reel": patch("denza.pipeline.telegram.send_reel"),
            "upload": patch("denza.pipeline.publish.upload_release_asset", return_value="https://media.example.test/review.mp4"),
            "render": patch("denza.pipeline.render_reel", return_value={
                "video_path": str(Path(temp.name) / "review.mp4"),
                "duration_sec": 30, "resolution": "720x1280", "size_mb": 1,
                "cover_path": str(Path(temp.name) / "cover.jpg"),
            }),
            "sanitize": patch("denza.pipeline.sanitize_script", side_effect=lambda script, brain: script),
            "qc": patch("denza.pipeline.evaluate_script", return_value={"passed": True, "score": 95, "checks": []}),
        }
        mocks = {name: p.start() for name, p in patches.items()}
        self.addCleanup(lambda: [p.stop() for p in reversed(list(patches.values()))])
        return mocks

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
        mocks = self._run_patches()
        complete, calls = self._provider(decision)
        provider_patch = patch("denza.team_runtime.complete_json", side_effect=complete)
        provider_patch.start()
        self.addCleanup(provider_patch.stop)
        jobs = pipeline.run_pipeline(count=1, topic_override="Acceptance topic")
        return jobs, mocks, calls

    def test_topic_runs_five_agents_two_judges_then_renders_for_human_approval(self):
        jobs, mocks, calls = self._run_with_provider("approve")
        self.assertEqual(len(calls), 7)
        prefixes = [
            "Research the supplied topic", "Plan audience and story", "Write an original short video script",
            "Edit the creator script", "Prepare delivery metadata only; never publish",
        ]
        self.assertTrue(all(call.startswith(prefix) for call, prefix in zip(calls[:5], prefixes)))
        self.assertTrue(calls[5].startswith("Review safety"))
        self.assertTrue(calls[6].startswith("Review hook"))
        self.assertEqual(jobs[0]["status"], "awaiting_approval")
        self.assertEqual(jobs[0]["mode"], "approve")
        self.assertEqual(jobs[0]["team_review"]["judge_results"]["sentinel"]["decision"], "approve")
        self.assertEqual(jobs[0]["team_review"]["judge_results"]["oracle"]["decision"], "approve")
        self.assertEqual(len(jobs[0]["team_review"]["agent_results"]), 5)
        self.assertTrue(jobs[0]["team_review"]["human_approval_required"])
        self.assertFalse(jobs[0]["team_review"]["published"])
        mocks["render"].assert_called_once()
        mocks["upload"].assert_called_once()

    def test_rejected_judge_evidence_persists_and_render_publish_are_blocked(self):
        jobs, mocks, calls = self._run_with_provider("reject")
        self.assertEqual(len(calls), 7)
        self.assertEqual(jobs[0]["status"], "rejected")
        self.assertEqual(jobs[0]["team_review"]["team_status"], "rejected_by_judge")
        self.assertEqual(jobs[0]["team_review"]["judge_results"]["oracle"]["decision"], "reject")
        self.assertEqual(len(jobs[0]["team_review"]["agent_results"]), 5)
        self.assertTrue(jobs[0]["team_review"]["human_approval_required"])
        self.assertFalse(jobs[0]["team_review"]["published"])
        mocks["render"].assert_not_called()
        mocks["upload"].assert_not_called()


if __name__ == "__main__":
    unittest.main()
