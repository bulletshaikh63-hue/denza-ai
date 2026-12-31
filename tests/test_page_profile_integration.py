import io
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from denza import cli


class PageProfileIntegrationTests(unittest.TestCase):
    def test_cli_forwards_selected_page_id_to_pipeline(self):
        with patch.object(cli, "run_pipeline", return_value=[]) as run:
            with redirect_stdout(io.StringIO()):
                cli.main(["run", "--page-id", "creator_main"])
        run.assert_called_once_with(
            count=1, topic_override="", mode_override="", force=False,
            page_id="creator_main",
        )

    def test_cli_keeps_legacy_default_when_page_id_is_omitted(self):
        with patch.object(cli, "run_pipeline", return_value=[]) as run:
            with redirect_stdout(io.StringIO()):
                cli.main(["run"])
        run.assert_called_once_with(
            count=1, topic_override="", mode_override="", force=False,
            page_id="",
        )

    def test_dashboard_saves_profiles_and_dispatches_selected_id(self):
        app = (ROOT / "docs" / "app.js").read_text(encoding="utf-8")
        self.assertIn("data/pages/' + result.pageId + '/style.json", app)
        self.assertIn("inputs: { topic: topic, count: String(count), mode: mode, page_id: $('run-page-id').value || '' }", app)
        self.assertIn("state.pageProfiles.push(result.pageId)", app)
        self.assertIn("suggestion.account !== state.activePageId", app)
        self.assertIn("denza: approve analytics feedback for ", app)
        self.assertIn("preferred_hooks: lines('pp-preferred-hooks')", app)
        html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="pp-preferred-hooks"', html)

    def test_workflow_forwards_page_id_to_cli(self):
        workflow = (ROOT / ".github" / "workflows" / "autopilot.yml").read_text(encoding="utf-8")
        self.assertIn("page_id:", workflow)
        self.assertIn("DENZA_PAGE_ID: ${{ github.event.inputs.page_id || '' }}", workflow)
        self.assertIn('--page-id "$DENZA_PAGE_ID"', workflow)


if __name__ == "__main__":
    unittest.main()
