import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ParityDashboardTests(unittest.TestCase):
    def test_all_new_workspace_views_are_present(self):
        html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
        for tab in ("research", "media", "calendar", "analytics"):
            self.assertIn('data-tab="' + tab + '"', html)
            self.assertIn('id="view-' + tab + '"', html)

    def test_media_workflows_are_connected_from_dashboard(self):
        js = (ROOT / "docs" / "app.js").read_text(encoding="utf-8")
        for workflow in ("research.yml", "long-video-worker.yml", "reference-analysis.yml",
                         "voiceover-sync.yml", "live-stream-worker.yml"):
            self.assertIn(workflow, js)
        self.assertIn("workflow_dispatch", (ROOT / ".github" / "workflows" / "research.yml").read_text())

    def test_analytics_explicitly_distinguishes_imported_from_live_metrics(self):
        html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Imported metrics stay in this browser only", html)
        self.assertIn("no live platform API is claimed", html)

    def test_carousel_runs_surface_successful_export_artifacts(self):
        js = (ROOT / "docs" / "app.js").read_text(encoding="utf-8")
        self.assertIn("/actions/runs/' + encodeURIComponent(String(r.id)) + '/artifacts", js)
        self.assertIn("Export ready:", js)
        self.assertIn("artifact.expires_at", js)
        self.assertIn("no downloadable artifact is currently listed", js)

    def test_media_processing_requires_explicit_rights_attestation(self):
        html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
        js = (ROOT / "docs" / "app.js").read_text(encoding="utf-8")
        for field in ("long-video-rights", "reference-rights", "voice-sync-rights", "live-capture-rights"):
            self.assertIn('id="' + field + '" type="checkbox"', html)
            self.assertIn("$(" + "'" + field + "'" + ").checked", js)
        self.assertIn("permission to process it", js)
        self.assertIn("permission to analyze it", js)
        self.assertIn("explicit recording permission", js)

    def test_calendar_is_approval_gated(self):
        js = (ROOT / "docs" / "app.js").read_text(encoding="utf-8")
        self.assertIn("human_approved: approved", js)
        self.assertIn("Publishing is still a separate action", js)

    def test_github_token_is_session_scoped_not_persisted(self):
        js = (ROOT / "docs" / "app.js").read_text(encoding="utf-8")
        self.assertIn("sessionStorage.setItem('denza_github_token_v1'", js)
        self.assertIn("sessionStorage.removeItem('denza_github_token_v1')", js)
        self.assertIn("loadSessionToken() || state.settings.token || ''", js)
        self.assertIn("saveLS(LS_SETTINGS, { repo:", js)
        self.assertNotIn("saveLS(LS_SETTINGS, state.settings)", js)


if __name__ == "__main__":
    unittest.main()
