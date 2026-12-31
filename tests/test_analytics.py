import unittest
from denza.analytics import AnalyticsError, import_metrics_csv, summarize_performance


class AnalyticsTests(unittest.TestCase):
    def test_csv_import_and_above_usual_signal_is_account_scoped(self):
        rows = [
            {"account_id":"page_a","content_id":"1","platform":"instagram","posted_at":"2026-12-01T10:00:00+05:30","views":100},
            {"account_id":"page_a","content_id":"2","platform":"instagram","posted_at":"2026-12-02T10:00:00+05:30","views":120},
            {"account_id":"page_a","content_id":"3","platform":"instagram","posted_at":"2026-12-03T10:00:00+05:30","views":110},
            {"account_id":"page_a","content_id":"4","platform":"instagram","posted_at":"2026-12-04T10:00:00+05:30","views":200},
            {"account_id":"page_b","content_id":"5","platform":"instagram","posted_at":"2026-12-04T10:00:00+05:30","views":50},
        ]
        csv_text = "account_id,content_id,platform,posted_at,views\n" + "".join(
            f"{r['account_id']},{r['content_id']},{r['platform']},{r['posted_at']},{r['views']}\n" for r in rows)
        result = summarize_performance(import_metrics_csv(csv_text))
        item = next(x for x in result["items"] if x["content_id"] == "4")
        self.assertTrue(item["above_usual"])
        self.assertEqual(item["baseline_views"], 110)
        self.assertFalse(result["live_api_connected"])

    def test_rejects_invalid_metrics(self):
        with self.assertRaises(AnalyticsError):
            import_metrics_csv("account_id,content_id,platform,posted_at,views\na,b,instagram,2026-01-01,-1\n")

    def test_small_sample_does_not_claim_above_usual(self):
        rows = [{"account_id":"a","content_id":str(i),"platform":"youtube","posted_at":"2026-12-01","views":1000} for i in range(2)]
        result = summarize_performance(rows)
        self.assertFalse(any(x["above_usual"] for x in result["items"]))


if __name__ == "__main__":
    unittest.main()
