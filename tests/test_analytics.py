import unittest
from denza.analytics import AnalyticsError, validate_metric_row, build_import_provenance, derive_feedback_suggestions, import_metrics_csv, summarize_performance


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
        self.assertEqual(item["baseline_views"], 115)
        self.assertFalse(result["live_api_connected"])

    def test_duplicate_content_rows_cannot_inflate_imported_baselines(self):
        csv_text = (
            "account_id,content_id,platform,posted_at,views\n"
            "page_a,reel_1,instagram,2026-12-01T10:00:00+00:00,100\n"
            "page_a,reel_1,instagram,2026-12-02T10:00:00+00:00,900\n"
        )
        with self.assertRaisesRegex(AnalyticsError, "Duplicate content_id"):
            import_metrics_csv(csv_text)

    def test_duplicate_rows_are_rejected_by_direct_feedback_helpers(self):
        row = {"account_id": "page_a", "content_id": "reel_1", "platform": "instagram",
               "posted_at": "2026-12-20", "views": 100, "hook_type": "question"}
        with self.assertRaisesRegex(AnalyticsError, "Duplicate content_id"):
            summarize_performance([row, {**row, "views": 900}])
        with self.assertRaisesRegex(AnalyticsError, "Duplicate content_id"):
            derive_feedback_suggestions([row, {**row, "views": 900}])

    def test_csv_rejects_duplicate_or_blank_headers(self):
        for csv_text in (
            "account_id,content_id,platform,posted_at,views,views\n",
            "account_id,,platform,posted_at,views\n",
        ):
            with self.subTest(csv_text=csv_text), self.assertRaisesRegex(AnalyticsError, "headers"):
                import_metrics_csv(csv_text + "a,b,instagram,2026-12-01,10\n")

    def test_csv_rejects_short_and_overwide_rows(self):
        cases = (
            "account_id,content_id,platform,posted_at,views\na,b,instagram,2026-12-01\n",
            "account_id,content_id,platform,posted_at,views\na,b,instagram,2026-12-01,10,unexpected\n",
        )
        for csv_text in cases:
            with self.subTest(csv_text=csv_text), self.assertRaises(AnalyticsError):
                import_metrics_csv(csv_text)

    def test_csv_header_count_is_bounded(self):
        headers = ["account_id", "content_id", "platform", "posted_at", "views"]
        headers.extend(f"extra_{index}" for index in range(60))
        csv_text = ",".join(headers) + "\n" + ",".join(["a", "b", "instagram", "2026-12-01", "10"] + [""] * 60) + "\n"
        with self.assertRaisesRegex(AnalyticsError, "headers"):
            import_metrics_csv(csv_text)

    def test_rejects_future_import_timestamps(self):
        base = {"account_id": "a", "content_id": "1", "platform": "youtube",
                "posted_at": "2026-12-20", "views": 10}
        with self.assertRaisesRegex(AnalyticsError, "cannot be in the future"):
            build_import_provenance([base], imported_at="2999-01-01T00:00:00+00:00")

    def test_rejects_non_text_identity_and_import_timestamps(self):
        base = {"account_id": "a", "content_id": "1", "platform": "youtube",
                "posted_at": "2026-12-20", "views": 10}
        for field in ("account_id", "content_id", "platform", "posted_at"):
            with self.subTest(field=field), self.assertRaises(AnalyticsError):
                validate_metric_row({**base, field: 123})
        with self.assertRaises(AnalyticsError):
            build_import_provenance([base], imported_at=123)
        with self.assertRaises(AnalyticsError):
            build_import_provenance([base], imported_at="  ")

    def test_rejects_non_integer_and_non_finite_numeric_inputs(self):
        base = {"account_id": "a", "content_id": "1", "platform": "youtube",
                "posted_at": "2026-12-20", "views": 10}
        for value in (1.0, 1.5, float("inf"), float("-inf"), float("nan"), "1.0", "1e2", "-1"):
            with self.subTest(value=value), self.assertRaises(AnalyticsError):
                validate_metric_row({**base, "views": value})
        for field in ("caption_length", "duration_sec"):
            for value in (2.0, float("inf"), float("nan"), "2.0"):
                with self.subTest(field=field, value=value), self.assertRaises(AnalyticsError):
                    validate_metric_row({**base, field: value})
        self.assertEqual(validate_metric_row({**base, "views": "001"})["views"], 1)

    def test_direct_analytics_helpers_bound_row_counts(self):
        base = {"account_id": "a", "platform": "youtube", "posted_at": "2026-12-20", "views": 10}
        for rows in (None, [], [{**base, "content_id": str(i)} for i in range(10001)]):
            with self.subTest(row_count=None if rows is None else len(rows)):
                with self.assertRaises(AnalyticsError):
                    summarize_performance(rows)
                with self.assertRaises(AnalyticsError):
                    derive_feedback_suggestions(rows)

    def test_rejects_invalid_metrics(self):
        with self.assertRaises(AnalyticsError):
            import_metrics_csv("account_id,content_id,platform,posted_at,views\na,b,instagram,2026-01-01,-1\n")

    def test_feedback_suggestions_are_page_scoped_and_never_auto_change_profiles(self):
        rows = []
        for index, views in enumerate([100, 110, 120, 300, 320, 350]):
            rows.append({
                "account_id": "page_a", "content_id": str(index), "platform": "instagram",
                "posted_at": "2026-12-01", "views": views,
                "content_pillar": "tutorial" if index >= 3 else "news",
                "hook_type": "question" if index >= 3 else "statement",
            })
        rows.extend([
            {"account_id": "page_b", "content_id": "x", "platform": "instagram",
             "posted_at": "2026-12-01", "views": 900, "content_pillar": "tutorial"},
            {"account_id": "page_b", "content_id": "y", "platform": "instagram",
             "posted_at": "2026-12-02", "views": 900, "content_pillar": "tutorial"},
            {"account_id": "page_b", "content_id": "z", "platform": "instagram",
             "posted_at": "2026-12-03", "views": 900, "content_pillar": "tutorial"},
        ])
        result = derive_feedback_suggestions(rows)
        tutorial = next(item for item in result["suggestions"]
                        if item["account_id"] == "page_a" and item["dimension"] == "content_pillar"
                        and item["value"] == "tutorial")
        self.assertGreater(tutorial["uplift_ratio"], 1.0)
        self.assertEqual(tutorial["comparison_basis"], "other_labeled_posts_same_page_and_platform")
        self.assertEqual(tutorial["comparison_sample_count"], 3)
        self.assertEqual(tutorial["comparison_median_views"], 110.0)
        self.assertFalse(tutorial["automatic_profile_change"])
        self.assertFalse(result["automatic_profile_change"])

    def test_feedback_requires_a_distinct_labeled_comparison_group(self):
        rows = [
            {"account_id": "page_a", "content_id": str(i), "platform": "instagram",
             "posted_at": "2026-12-20", "views": 100 + i * 10, "content_pillar": "tutorial"}
            for i in range(4)
        ]
        result = derive_feedback_suggestions(rows, imported_at="2026-12-31T00:00:00+00:00")
        self.assertEqual(result["suggestions"], [])

    def test_baseline_configuration_rejects_non_integer_samples_and_non_finite_thresholds(self):
        rows = [{"account_id": "a", "content_id": "1", "platform": "youtube",
                 "posted_at": "2026-12-20", "views": 10}]
        for value in (True, 2.5, "3", 1):
            with self.subTest(min_samples=value), self.assertRaises(AnalyticsError):
                summarize_performance(rows, min_samples=value)
            with self.subTest(feedback_min_samples=value), self.assertRaises(AnalyticsError):
                derive_feedback_suggestions(rows, min_samples=value)
        for threshold in (True, float("nan"), float("inf"), float("-inf"), "1.5"):
            with self.subTest(uplift_ratio=threshold), self.assertRaises(AnalyticsError):
                summarize_performance(rows, uplift_ratio=threshold)

    def test_small_sample_does_not_claim_above_usual(self):
        rows = [{"account_id":"a","content_id":str(i),"platform":"youtube","posted_at":"2026-12-01","views":1000} for i in range(2)]
        result = summarize_performance(rows)
        self.assertFalse(any(x["above_usual"] for x in result["items"]))


    def test_provenance_reports_source_coverage_and_freshness(self):
        rows = [
            {"account_id": "page_a", "content_id": "1", "platform": "instagram",
             "posted_at": "2026-12-20T10:00:00+05:30", "views": 100},
            {"account_id": "page_b", "content_id": "2", "platform": "youtube",
             "posted_at": "2026-11-01T10:00:00+05:30", "views": 200},
        ]
        result = summarize_performance(rows)
        self.assertEqual(result["provenance"]["source"], "user_imported_platform_insights_csv")
        provenance = build_import_provenance(rows, imported_at="2026-12-31T00:00:00+00:00")
        self.assertEqual(provenance["source"], "user_imported_platform_insights_csv")
        self.assertFalse(provenance["live_api_connected"])
        self.assertEqual(provenance["row_count"], 2)
        self.assertEqual(provenance["account_count"], 2)
        self.assertEqual(provenance["platform_count"], 2)
        self.assertEqual(provenance["freshness_status"], "fresh")
        self.assertEqual(provenance["latest_post_age_days"], 10)

    def test_provenance_marks_old_or_unparseable_data(self):
        old_rows = [{"account_id": "a", "content_id": "1", "platform": "youtube",
                     "posted_at": "2026-10-01T00:00:00+00:00", "views": 10}]
        old = build_import_provenance(old_rows, imported_at="2026-12-31T00:00:00+00:00")
        self.assertEqual(old["freshness_status"], "stale")
        bad_rows = [{"account_id": "a", "content_id": "1", "platform": "youtube",
                     "posted_at": "not-a-date", "views": 10}]
        unknown = build_import_provenance(bad_rows, imported_at="2026-12-31T00:00:00+00:00")
        self.assertEqual(unknown["freshness_status"], "unknown")
        self.assertEqual(unknown["invalid_or_future_date_count"], 1)

    def test_provenance_rejects_invalid_freshness_configuration(self):
        row = {"account_id": "a", "content_id": "1", "platform": "youtube",
               "posted_at": "2026-12-01", "views": 10}
        with self.assertRaises(AnalyticsError):
            build_import_provenance([row], stale_after_days=0)



    def test_stale_or_unknown_metrics_cannot_be_approved_as_feedback(self):
        rows = []
        for index, views in enumerate([100, 110, 120, 300, 320, 350]):
            rows.append({
                "account_id": "page_a", "content_id": str(index), "platform": "instagram",
                "posted_at": "2026-10-01", "views": views,
                "content_pillar": "tutorial" if index >= 3 else "news",
            })
        stale = derive_feedback_suggestions(rows, imported_at="2026-12-31T00:00:00+00:00")
        tutorial = next(item for item in stale["suggestions"] if item["value"] == "tutorial")
        self.assertEqual(stale["provenance"]["freshness_status"], "stale")
        self.assertFalse(tutorial["eligible_for_approval"])
        self.assertEqual(tutorial["approval_block_reason"], "stale_or_unknown_metrics_freshness")

        unknown_rows = [dict(rows[0], posted_at="not-a-date")]
        unknown = derive_feedback_suggestions(unknown_rows, imported_at="2026-12-31T00:00:00+00:00")
        self.assertEqual(unknown["provenance"]["freshness_status"], "unknown")
        self.assertFalse(any(item["eligible_for_approval"] for item in unknown["suggestions"]))

    def test_fresh_positive_feedback_is_eligible_for_human_approval(self):
        rows = []
        for index, views in enumerate([100, 110, 120, 300, 320, 350]):
            rows.append({
                "account_id": "page_a", "content_id": str(index), "platform": "instagram",
                "posted_at": "2026-12-20", "views": views,
                "content_pillar": "tutorial" if index >= 3 else "news",
            })
        result = derive_feedback_suggestions(rows, imported_at="2026-12-31T00:00:00+00:00")
        tutorial = next(item for item in result["suggestions"] if item["value"] == "tutorial")
        self.assertTrue(tutorial["eligible_for_approval"])
        self.assertIsNone(tutorial["approval_block_reason"])
    def test_fresh_metrics_with_future_post_dates_are_not_approval_eligible(self):
        rows = []
        for index, views in enumerate([100, 110, 120, 300, 320, 350]):
            rows.append({
                "account_id": "page_a", "content_id": str(index), "platform": "instagram",
                "posted_at": "2026-12-20" if index < 5 else "2027-01-05", "views": views,
                "content_pillar": "tutorial" if index >= 3 else "news",
            })
        result = derive_feedback_suggestions(rows, imported_at="2026-12-31T00:00:00+00:00")
        tutorial = next(item for item in result["suggestions"] if item["value"] == "tutorial")
        self.assertEqual(result["provenance"]["freshness_status"], "fresh")
        self.assertEqual(result["provenance"]["invalid_or_future_date_count"], 1)
        self.assertFalse(tutorial["eligible_for_approval"])
        self.assertEqual(tutorial["approval_block_reason"], "invalid_or_future_post_dates")


if __name__ == "__main__":
    unittest.main()
