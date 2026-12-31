import unittest
from unittest.mock import Mock
from denza.competitor_research import (
    CompetitorResearchError, fetch_youtube_competitor_baselines, normalize_channel_ids,
)

CHANNEL = "UC" + "a" * 22

class CompetitorResearchTests(unittest.TestCase):
    def test_normalizes_and_deduplicates_channel_ids(self):
        self.assertEqual(normalize_channel_ids(CHANNEL + "," + CHANNEL), [CHANNEL])

    def test_rejects_non_channel_ids_and_more_than_ten(self):
        with self.assertRaises(CompetitorResearchError):
            normalize_channel_ids("not-a-channel")
        with self.assertRaises(CompetitorResearchError):
            normalize_channel_ids(",".join("UC" + chr(97 + i) * 22 for i in range(11)))

    def test_requires_api_key_only_when_channels_requested(self):
        self.assertEqual(fetch_youtube_competitor_baselines("", ""), [])
        with self.assertRaises(CompetitorResearchError):
            fetch_youtube_competitor_baselines(CHANNEL, "")

    def test_uses_public_video_statistics_and_median_baseline(self):
        channel = Mock()
        channel.raise_for_status.return_value = None
        channel.json.return_value = {"items": [{"snippet": {"title": "Sample Channel"}, "statistics": {"subscriberCount": "1000", "viewCount": "50000", "videoCount": "120"}}]}
        search = Mock()
        search.raise_for_status.return_value = None
        search.json.return_value = {"items": [{"id": {"videoId": "abcdefghijk"}},
                                              {"id": {"videoId": "lmnopqrstuv"}},
                                              {"id": {"videoId": "wxyz1234567"}}]}
        videos = Mock()
        videos.raise_for_status.return_value = None
        videos.json.return_value = {"items": [
            {"id": "abcdefghijk", "snippet": {"title": "One"}, "statistics": {"viewCount": "100", "likeCount": "10", "commentCount": "2"}},
            {"id": "lmnopqrstuv", "snippet": {"title": "Two"}, "statistics": {"viewCount": "300", "likeCount": "30", "commentCount": "6"}},
            {"id": "wxyz1234567", "snippet": {"title": "Three"}, "statistics": {"viewCount": "200", "likeCount": "20", "commentCount": "4"}},
        ]}
        session = Mock()
        session.get.side_effect = [channel, search, videos]
        result = fetch_youtube_competitor_baselines(CHANNEL, "test-key", session=session)
        self.assertEqual(result[0]["median_views"], 200)
        self.assertEqual(result[0]["median_likes"], 20)
        self.assertTrue(result[0]["baseline_ready"])
        self.assertEqual(result[0]["sample_count"], 3)
        self.assertEqual(result[0]["channel"]["title"], "Sample Channel")
        self.assertEqual(result[0]["channel"]["subscriber_count"], 1000)
        self.assertTrue(result[0]["videos"][1]["above_usual"])
        self.assertEqual(result[0]["videos"][1]["usual_multiplier"], 1.5)
        self.assertEqual(session.get.call_count, 3)

if __name__ == "__main__":
    unittest.main()
