import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from denza import pipeline


class TeamPipelineGateTests(unittest.TestCase):
    @patch("denza.pipeline.publish.upload_release_asset")
    @patch("denza.pipeline.render_reel")
    @patch("denza.pipeline.telegram.send_message")
    @patch("denza.pipeline.sync_dashboard")
    @patch("denza.pipeline.save_queue")
    @patch("denza.pipeline.run_team_for_script", side_effect=RuntimeError("judge rejected"))
    @patch("denza.pipeline._pick_topic", return_value={"title": "Test topic", "kind": "brief"})
    @patch("denza.pipeline.load_history", return_value=[])
    @patch("denza.pipeline.load_queue", return_value=[])
    @patch("denza.pipeline.load_state", return_value={})
    @patch("denza.pipeline.load_brain", return_value={"team_mode_enabled": True, "mode": "auto"})
    def test_team_failure_blocks_render_publish_and_forces_approval_mode(
        self, brain, state, queue, history, topic, team, save, sync, telegram, render, upload
    ):
        jobs = pipeline.run_pipeline(count=1)
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]["status"], "rejected")
        self.assertEqual(jobs[0]["mode"], "approve")
        self.assertEqual(jobs[0]["team_review"]["team_status"], "blocked")
        self.assertFalse(jobs[0]["team_review"]["published"])
        render.assert_not_called()
        upload.assert_not_called()
        save.assert_called_once()
        sync.assert_called_once()


if __name__ == "__main__":
    unittest.main()
