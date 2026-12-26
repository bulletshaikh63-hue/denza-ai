import unittest
from unittest import mock

from denza import sources


class RelativeSourceUrlTests(unittest.TestCase):
    def test_open_graph_relative_image_url_is_resolved(self):
        response = type("Response", (), {
            "status_code": 200,
            "text": '<meta property="og:image" content="../assets/cover.jpg">',
        })()
        with (
            mock.patch.object(sources, "http_session", return_value=object()),
            mock.patch.object(sources, "safe_get", return_value=response),
            mock.patch.object(sources, "validate_public_url", side_effect=lambda value, **kwargs: value) as validate,
        ):
            result = sources.fetch_og_image("https://publisher.example/articles/story")
        self.assertEqual(result, "https://publisher.example/assets/cover.jpg")
        self.assertEqual(validate.call_args.args[0], "https://publisher.example/assets/cover.jpg")

    def test_open_graph_protocol_relative_image_url_is_resolved(self):
        response = type("Response", (), {
            "status_code": 200,
            "text": '<meta property="og:image" content="//cdn.example/cover.jpg">',
        })()
        with (
            mock.patch.object(sources, "http_session", return_value=object()),
            mock.patch.object(sources, "safe_get", return_value=response),
            mock.patch.object(sources, "validate_public_url", side_effect=lambda value, **kwargs: value),
        ):
            result = sources.fetch_og_image("https://publisher.example/articles/story")
        self.assertEqual(result, "https://cdn.example/cover.jpg")


if __name__ == "__main__":
    unittest.main()
