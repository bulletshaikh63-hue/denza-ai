import os
import unittest
from unittest import mock

from denza.sources import _configured_source_hosts


class SourceHostConfigurationTests(unittest.TestCase):
    def test_unset_allowlist_keeps_public_source_mode(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(_configured_source_hosts())

    def test_empty_allowlist_keeps_public_source_mode(self):
        with mock.patch.dict(os.environ, {"DENZA_SOURCE_ALLOWED_HOSTS": " ,  "}, clear=True):
            self.assertIsNone(_configured_source_hosts())

    def test_parses_comma_separated_allowlist(self):
        with mock.patch.dict(
            os.environ,
            {"DENZA_SOURCE_ALLOWED_HOSTS": " news.example.com,example.org , "},
            clear=True,
        ):
            self.assertEqual(
                _configured_source_hosts(),
                ("news.example.com", "example.org"),
            )


if __name__ == "__main__":
    unittest.main()
