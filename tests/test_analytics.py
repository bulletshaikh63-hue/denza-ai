import tempfile
import unittest
from pathlib import Path

from denza.analytics import AnalyticsError, AnalyticsStore


class AnalyticsStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "analytics.sqlite3"
        self.store = AnalyticsStore(self.path)
        self.metrics = {
            "views": 1000, "reach": 800, "likes": 80, "comments": 10,
            "shares": 5, "saves": 25, "clicks": 12,
        }

    def record(self, page="pageA", post="post-1", source="live_api", topic="science", metrics=None):
        self.store.record(
            page_id=page, platform="instagram", post_id=post,
            measured_at="2026-12-27T10:00:00+05:30", source=source,
            metrics=metrics or self.metrics, topic_tag=topic,
        )

    def test_records_and_summarizes_authorized_live_metrics(self):
        self.record()
        summary = self.store.summary("pageA")
        self.assertTrue(summary["is_live_data"])
        self.assertEqual(summary["posts"], 1)
        self.assertEqual(summary["views"], 1000)
        self.assertEqual(summary["interactions"], 120)
        self.assertEqual(summary["engagement_rate_percent"], 15.0)

    def test_sample_data_never_mixes_with_live_metrics(self):
        self.record(source="live_api", post="live-1")
        self.record(source="sample", post="sample-1", metrics={
            "views": 50000, "reach": 40000, "likes": 10000,
            "comments": 1000, "shares": 500, "saves": 3000, "clicks": 2000,
        })
        live = self.store.summary("pageA", source="live_api")
        sample = self.store.summary("pageA", source="sample")
        self.assertEqual(live["views"], 1000)
        self.assertEqual(sample["views"], 50000)
        self.assertFalse(sample["is_live_data"])

    def test_pages_are_isolated_and_persist_across_instances(self):
        self.record(page="pageA")
        self.record(page="pageB", post="post-2", metrics={"views": 1, "reach": 1, "likes": 0, "comments": 0, "shares": 0, "saves": 0, "clicks": 0})
        reopened = AnalyticsStore(self.path)
        self.assertEqual(reopened.summary("pageA")["posts"], 1)
        self.assertEqual(reopened.summary("pageB")["views"], 1)

    def test_top_topics_requires_minimum_live_samples(self):
        for i in range(3):
            self.record(post=f"science-{i}", topic="science")
        self.record(post="one-tech", topic="tech")
        topics = self.store.top_topics("pageA", minimum_posts=3)
        self.assertEqual([item["topic_tag"] for item in topics], ["science"])
        self.assertTrue(topics[0]["is_live_data"])

    def test_rejects_invalid_source_metrics_ids_and_timestamps(self):
        with self.assertRaises(AnalyticsError):
            self.record(source="sample+live")
        for invalid in (True, -1, 1.5, "10"):
            bad = dict(self.metrics, views=invalid)
            with self.assertRaises(AnalyticsError):
                self.record(metrics=bad)
        with self.assertRaises(AnalyticsError):
            self.store.record(
                page_id="../other", platform="instagram", post_id="p",
                measured_at="2026-12-27T10:00:00", source="live_api", metrics=self.metrics,
            )
        with self.assertRaises(AnalyticsError):
            self.store.record(
                page_id="pageA", platform="instagram", post_id="p",
                measured_at="2026-12-27T10:00:00", source="live_api", metrics=self.metrics,
            )
        with self.assertRaises(AnalyticsError):
            self.store.record(
                page_id="pageA", platform="tiktok", post_id="p",
                measured_at="2026-12-27T10:00:00Z", source="live_api", metrics=self.metrics,
            )

    def test_top_topics_rejects_invalid_minimum(self):
        for value in (True, 0, 101, 1.5):
            with self.subTest(value=value):
                with self.assertRaises(AnalyticsError):
                    self.store.top_topics("pageA", minimum_posts=value)


if __name__ == "__main__":
    unittest.main()
