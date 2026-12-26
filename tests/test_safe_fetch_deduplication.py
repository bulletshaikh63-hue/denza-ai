import sys
import types
import unittest
from types import SimpleNamespace
from unittest import mock

from denza import sources


class SourceCandidateDeduplicationTests(unittest.TestCase):
    def _run(self, entries, state=None):
        parser = types.SimpleNamespace(
            parse=mock.Mock(return_value=SimpleNamespace(entries=entries))
        )
        with (
            mock.patch.dict(sys.modules, {"feedparser": parser}),
            mock.patch.object(sources, "http_session", return_value=object()),
            mock.patch.object(sources, "safe_get", return_value=SimpleNamespace(content=b"rss")),
            mock.patch.object(sources, "validate_public_url", side_effect=lambda value, **kwargs: value),
        ):
            return sources.fetch_candidates({}, state or {}, limit=10)

    def test_duplicate_links_in_one_feed_are_emitted_once(self):
        first = SimpleNamespace(title="Same story", link="https://news.example/story",
                                summary="", media_thumbnail=[], source={}, published="")
        second = SimpleNamespace(title="Same story revised", link="https://news.example/story",
                                 summary="", media_thumbnail=[], source={}, published="")
        result = self._run([first, second])
        self.assertEqual(len(result), 1)

    def test_duplicate_titles_in_one_feed_are_emitted_once(self):
        first = SimpleNamespace(title="Repeated headline", link="https://news.example/1",
                                summary="", media_thumbnail=[], source={}, published="")
        second = SimpleNamespace(title="Repeated headline", link="https://news.example/2",
                                 summary="", media_thumbnail=[], source={}, published="")
        result = self._run([first, second])
        self.assertEqual(len(result), 1)

    def test_malformed_persisted_seen_entries_do_not_crash(self):
        entry = SimpleNamespace(title="Fresh story", link="https://news.example/fresh",
                                summary="", media_thumbnail=[], source={}, published="")
        result = self._run([entry], {"seen_urls": [{}], "seen_titles": [None]})
        self.assertEqual(len(result), 1)


if __name__ == "__main__":
    unittest.main()
