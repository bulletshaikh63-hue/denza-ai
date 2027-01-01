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

    def test_carousel_runs_surface_approval_preview_and_download_actions(self):
        js = (ROOT / "docs" / "app.js").read_text(encoding="utf-8")
        self.assertIn("/actions/runs/' +", js)
        self.assertIn("encodeURIComponent(String(run.id)) + '/artifacts?per_page=10", js)
        self.assertIn("denza-carousel-draft", js)
        self.assertIn("denza-carousel-export", js)
        self.assertIn("Approve &amp; Render", js)
        self.assertIn("Preview &amp; Verify", js)
        self.assertIn("Download ZIP", js)
        self.assertIn("/actions/artifacts/' + encodeURIComponent(String(artifactId)) + '/zip", js)
        self.assertIn("function verifyCarouselArtifact", js)

    def test_media_processing_requires_explicit_rights_attestation(self):
        html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
        js = (ROOT / "docs" / "app.js").read_text(encoding="utf-8")
        for field in ("long-video-rights", "reference-rights", "voice-sync-rights", "live-capture-rights"):
            self.assertIn('id="' + field + '" type="checkbox"', html)
            self.assertIn("$(" + "'" + field + "'" + ").checked", js)
        self.assertIn("permission to process it", js)
        self.assertIn("permission to analyze it", js)
        self.assertIn("explicit recording permission", js)

    def test_video_lab_supports_upload_first_media_import(self):
        html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
        js = (ROOT / "docs" / "app.js").read_text(encoding="utf-8")
        for field in ("long-video-file", "reference-file", "voice-video-file", "voice-audio-file"):
            self.assertIn('id="' + field + '" class="input" type="file"', html)
        for button in ("long-video-upload", "reference-upload", "voice-video-upload", "voice-audio-upload"):
            self.assertIn('id="' + button + '"', html)
        self.assertIn("async function uploadMediaAsset", js)
        self.assertIn("uploads.github.com/", js)
        self.assertIn("500 * 1024 * 1024", js)
        self.assertIn("browser_download_url", js)
        self.assertIn("wireMediaUpload('long-video-upload'", js)

    def test_failed_media_upload_cleans_up_empty_private_draft_release(self):
        js = (ROOT / "docs" / "app.js").read_text(encoding="utf-8")
        self.assertIn("Failed uploads must not leave empty private draft releases behind", js)
        self.assertIn("releases/' + release.id", js)
        self.assertIn("method: 'DELETE'", js)
        self.assertIn("Preserve the original upload error", js)

    def test_upload_first_media_import_uses_private_release_assets(self):
        html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
        js = (ROOT / "docs" / "app.js").read_text(encoding="utf-8")
        for field in ("long-video-file", "reference-file", "voice-video-file", "voice-audio-file"):
            self.assertIn('id="' + field + '" class="input" type="file"', html)
        self.assertIn("async function uploadMediaAsset", js)
        self.assertIn("draft: true", js)
        self.assertIn("uploads.github.com/", js)
        self.assertIn("500 * 1024 * 1024", js)
        self.assertIn("browser_download_url", js)
        for workflow in ("long-video-worker.yml", "reference-analysis.yml", "voiceover-sync.yml"):
            content = (ROOT / ".github" / "workflows" / workflow).read_text(encoding="utf-8")
            self.assertIn("GITHUB_TOKEN: ${{ secrets.GITHUB_TOKEN }}", content)
            self.assertIn("token=os.environ.get(\"GITHUB_TOKEN\")", content)

    def test_calendar_is_approval_gated(self):
        js = (ROOT / "docs" / "app.js").read_text(encoding="utf-8")
        self.assertIn("human_approved: approved", js)
        self.assertIn("Publishing is still a separate action", js)

    def test_calendar_audit_uses_verified_sha256_chain(self):
        js = (ROOT / "docs" / "app.js").read_text(encoding="utf-8")
        html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
        self.assertIn("async function calendarAuditDigest(payload)", js)
        self.assertIn("window.crypto.subtle.digest('SHA-256'", js)
        self.assertIn("async function verifyCalendarAudit(events)", js)
        self.assertIn("event.previous_hash !== previousHash", js)
        self.assertIn("Audit chain integrity check failed", js)
        self.assertIn("calendar-audit-integrity", html)
        self.assertIn("older legacy events unverified", js)

    def test_github_token_is_session_scoped_not_persisted(self):
        js = (ROOT / "docs" / "app.js").read_text(encoding="utf-8")
        self.assertIn("sessionStorage.setItem('denza_github_token_v1'", js)
        self.assertIn("sessionStorage.removeItem('denza_github_token_v1')", js)
        self.assertIn("loadSessionToken() || state.settings.token || ''", js)
        self.assertIn("saveLS(LS_SETTINGS, { repo:", js)
        self.assertNotIn("saveLS(LS_SETTINGS, state.settings)", js)


if __name__ == "__main__":
    unittest.main()
