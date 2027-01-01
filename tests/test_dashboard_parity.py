import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class DashboardParityTests(unittest.TestCase):
    def test_primary_feature_tabs_have_matching_views(self):
        html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
        for tab in ("studio", "brain", "run", "carousel", "research", "media", "calendar", "analytics", "dm"):
            self.assertIn('data-tab="' + tab + '"', html)
            self.assertIn('id="view-' + tab + '"', html)

    def test_carousel_dashboard_has_batch_approval_preview_and_download(self):
        html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
        app = (ROOT / "docs" / "app.js").read_text(encoding="utf-8")
        workflow = (ROOT / ".github" / "workflows" / "carousel.yml").read_text(encoding="utf-8")
        self.assertIn('id="carousel-topics"', html)
        self.assertIn('id="carousel-analysis-brief"', html)
        self.assertIn('id="carousel-style-preset"', html)
        self.assertIn('id="carousel-caption-style"', html)
        self.assertIn('id="carousel-preview-list"', html)
        self.assertIn("stage: 'draft'", app)
        self.assertIn("stage: 'render', source_run_id", app)
        self.assertIn("data-carousel-approve", app)
        self.assertIn("data-carousel-preview", app)
        self.assertIn("data-carousel-download", app)
        self.assertIn("function verifyCarouselArtifact", app)
        self.assertIn("100 * 1024 * 1024", app)
        self.assertIn("source_run_id", workflow)
        self.assertIn("actions/download-artifact@v4", workflow)
        self.assertIn("inputs.approved == true", workflow)
        self.assertIn("--stage render --approved", workflow)

    def test_calendar_exposes_persisted_approval_audit(self):
        html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
        app = (ROOT / "docs" / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="calendar-audit-list"', html)
        self.assertIn("calendarAudit", app)
        self.assertIn("slot_created_and_approved", app)
        self.assertIn("Update Denza approval calendar and audit trail", app)

    def test_research_dashboard_dispatches_competitor_channels(self):
        html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
        app = (ROOT / "docs" / "app.js").read_text(encoding="utf-8")
        workflow = (ROOT / ".github" / "workflows" / "research.yml").read_text(encoding="utf-8")
        self.assertIn('id="research-competitors"', html)
        self.assertIn("competitor_channels:", app)
        self.assertIn("YOUTUBE_API_KEY:", workflow)
        self.assertIn("analytics-feedback-list", html)
        self.assertIn("content_pillar", app)
        self.assertIn("hook_type", app)

if __name__ == "__main__":
    unittest.main()
