import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class DashboardParityTests(unittest.TestCase):
    def test_primary_feature_tabs_have_matching_views(self):
        html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
        for tab in ("studio", "brain", "run", "carousel", "research", "media", "calendar", "analytics", "dm"):
            self.assertIn('data-tab="' + tab + '"', html)
            self.assertIn('id="view-' + tab + '"', html)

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
