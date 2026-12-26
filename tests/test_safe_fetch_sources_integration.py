import sys
import types
import unittest
from types import SimpleNamespace
from unittest import mock

from denza import sources


class SourceFetchIntegrationTests(unittest.TestCase):
    def test_rss_fetch_passes_host_and_xml_policies(self):
        entry = SimpleNamespace(
            title="A researched headline",
            link="https://publisher.example/story/1",
            summary="A short summary",
            media_thumbnail=[],
            source={"title": "Publisher"},
            published="2026-12-26",
        )
        parser = types.SimpleNamespace(parse=mock.Mock(return_value=SimpleNamespace(entries=[entry])))
        response = SimpleNamespace(content=b"<rss/>")
        with (
            mock.patch.dict(sys.modules, {"feedparser": parser}),
            mock.patch.dict("os.environ", {"DENZA_SOURCE_ALLOWED_HOSTS": "news.google.com,publisher.example"}),
            mock.patch.object(sources, "http_session", return_value=object()),
            mock.patch.object(sources, "safe_get", return_value=response) as fetch,
            mock.patch.object(sources, "validate_public_url", side_effect=lambda value, **kwargs: value),
        ):
            result = sources.fetch_candidates(
                {"search_query": "AI research", "rss_feeds": []},
                {"seen_urls": [], "seen_titles": []},
                limit=1,
            )
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["title"], "A researched headline")
        self.assertEqual(fetch.call_args.kwargs["allowed_hosts"],
                         ("news.google.com", "publisher.example"))
        self.assertIn("application/rss+xml", fetch.call_args.kwargs["allowed_content_types"])
        self.assertEqual(fetch.call_args.kwargs["max_bytes"], 2_000_000)

    def test_rss_fetch_returns_empty_when_source_policy_rejects_feed(self):
        parser = types.SimpleNamespace(parse=mock.Mock())
        with (
            mock.patch.dict(sys.modules, {"feedparser": parser}),
            mock.patch.object(sources, "http_session", return_value=object()),
            mock.patch.object(sources, "safe_get", side_effect=ValueError("blocked")),
        ):
            result = sources.fetch_candidates({"rss_feeds": []}, {}, limit=2)
        self.assertEqual(result, [])

    def test_invalid_article_url_is_not_returned(self):
        entry = SimpleNamespace(
            title="Bad link",
            link="javascript:alert(1)",
            summary="",
            media_thumbnail=[],
            source={},
            published="",
        )
        parser = types.SimpleNamespace(parse=mock.Mock(return_value=SimpleNamespace(entries=[entry])))
        with (
            mock.patch.dict(sys.modules, {"feedparser": parser}),
            mock.patch.object(sources, "http_session", return_value=object()),
            mock.patch.object(sources, "safe_get", return_value=SimpleNamespace(content=b"rss")),
        ):
            self.assertEqual(sources.fetch_candidates({}, {}, limit=1), [])

    def test_open_graph_fetch_requires_html_content_type(self):
        response = SimpleNamespace(status_code=200, text='<meta property="og:image" content="https://cdn.example/a.jpg">')
        with (
            mock.patch.object(sources, "http_session", return_value=object()),
            mock.patch.object(sources, "safe_get", return_value=response) as fetch,
            mock.patch.object(sources, "validate_public_url", side_effect=lambda value, **kwargs: value),
        ):
            image = sources.fetch_og_image("https://publisher.example/article")
        self.assertEqual(image, "https://cdn.example/a.jpg")
        self.assertEqual(
            fetch.call_args.kwargs["allowed_content_types"],
            ("text/html", "application/xhtml+xml"),
        )

    def test_open_graph_policy_failure_returns_empty(self):
        with (
            mock.patch.object(sources, "http_session", return_value=object()),
            mock.patch.object(sources, "safe_get", side_effect=ValueError("blocked")),
        ):
            self.assertEqual(
                sources.fetch_og_image("https://publisher.example/article"),
                "",
            )


if __name__ == "__main__":
    unittest.main()
