import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza import pipeline
from denza.team_runtime import TeamReviewError


class TeamPipelineAcceptanceTests(unittest.TestCase):
    def _run_patches(self, team_side_effect=None, team_return=None):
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
            "team": patch("denza.pipeline.run_team_for_script"),
        }
        mocks = {name: p.start() for name, p in patches.items()}
        self.addCleanup(lambda: [p.stop() for p in reversed(list(patches.values()))])
        if team_side_effect is not None:
            mocks["team"].side_effect = team_side_effect
        else:
            mocks["team"].return_value = team_return
        return mocks

    def test_approved_judges_render_only_to_human_approval_queue(self):
        review = {
            "team_status": "ready_for_human_approval",
            "revision_rounds": 0,
            "agents": ["scout", "strategist", "creator", "editor", "publisher"],
            "judges": ["sentinel", "oracle"],
            "agent_results": {"editor": {"status": "ok"}},
            "judge_results": {
                "sentinel": {"decision": "approve", "evidence": "Safety checked"},
                "oracle": {"decision": "approve", "evidence": "Editorial checked"},
            },
            "human_approval_required": True,
            "published": False,
        }
        mocks = self._run_patches(team_return=(
            {"topic": "Acceptance topic", "hook": "A useful hook", "scenes": [{"narration": "Explain it."}],
             "caption": "Caption", "hashtags": []}, review
        ))
        jobs = pipeline.run_pipeline(count=1, topic_override="Acceptance topic")
        self.assertEqual(jobs[0]["status"], "awaiting_approval")
        self.assertEqual(jobs[0]["mode"], "approve")
        self.assertEqual(jobs[0]["team_review"]["judge_results"]["sentinel"]["decision"], "approve")
        self.assertTrue(jobs[0]["team_review"]["human_approval_required"])
        self.assertFalse(jobs[0]["team_review"]["published"])
        mocks["render"].assert_called_once()
        mocks["upload"].assert_called_once()

    def test_rejected_judge_evidence_persists_and_render_is_blocked(self):
        review = {
            "team_status": "rejected_by_judge",
            "revision_rounds": 0,
            "agents": ["scout", "strategist", "creator", "editor", "publisher"],
            "judges": ["sentinel", "oracle"],
            "agent_results": {"creator": {"status": "ok"}},
            "judge_results": {
                "sentinel": {"decision": "approve", "evidence": "Safe"},
                "oracle": {"decision": "reject", "evidence": "Unsupported claims"},
            },
            "error": "Team review blocked content: rejected_by_judge",
            "human_approval_required": True,
            "published": False,
        }
        mocks = self._run_patches(team_side_effect=TeamReviewError(
            "Team review blocked content: rejected_by_judge", review
        ))
        jobs = pipeline.run_pipeline(count=1, topic_override="Acceptance topic")
        self.assertEqual(jobs[0]["status"], "rejected")
        self.assertEqual(jobs[0]["team_review"]["team_status"], "rejected_by_judge")
        self.assertEqual(jobs[0]["team_review"]["judge_results"]["oracle"]["decision"], "reject")
        self.assertTrue(jobs[0]["team_review"]["human_approval_required"])
        self.assertFalse(jobs[0]["team_review"]["published"])
        mocks["render"].assert_not_called()
        mocks["upload"].assert_not_called()


if __name__ == "__main__":
    unittest.main()
