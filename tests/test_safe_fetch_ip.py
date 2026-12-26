import unittest
from unittest import mock

from denza.safe_fetch import UnsafeSourceURL, validate_public_url


class SafeFetchIpTests(unittest.TestCase):
    def test_rejects_empty_non_string_and_oversized_urls(self):
        for value in ("", None, 42, "https://example.com/" + "x" * 4100):
            with self.subTest(value=repr(value)), self.assertRaises(UnsafeSourceURL):
                validate_public_url(value)

    def test_rejects_private_reserved_and_loopback_ipv6(self):
        for value in (
            "https://[::1]/",
            "https://[fc00::1]/",
            "https://[fe80::1]/",
            "https://[::ffff:127.0.0.1]/",
        ):
            with self.subTest(value=value), self.assertRaises(UnsafeSourceURL):
                validate_public_url(value)

    def test_rejects_ipv4_reserved_ranges(self):
        for value in ("http://0.0.0.0/", "http://169.254.1.1/",
                      "http://192.168.1.1/", "http://224.0.0.1/"):
            with self.subTest(value=value), self.assertRaises(UnsafeSourceURL):
                validate_public_url(value)

    @mock.patch("denza.safe_fetch.socket.getaddrinfo", return_value=[
        (None, None, None, None, ("93.184.216.34", 443)),
        (None, None, None, None, ("2606:4700:4700::1111", 443)),
    ])
    def test_accepts_hostname_with_only_global_ipv4_and_ipv6_answers(self, _dns):
        self.assertEqual(
            validate_public_url("https://dualstack.example/"),
            "https://dualstack.example/",
        )

    @mock.patch("denza.safe_fetch.socket.getaddrinfo", return_value=[
        (None, None, None, None, ("93.184.216.34", 443)),
        (None, None, None, None, ("fe80::1", 443)),
    ])
    def test_rejects_hostname_with_link_local_ipv6_answer(self, _dns):
        with self.assertRaises(UnsafeSourceURL):
            validate_public_url("https://mixed-v6.example/")

    def test_rejects_local_internal_domain_suffixes(self):
        for value in ("https://router.local/", "https://service.internal/",
                      "https://printer.localhost/"):
            with self.subTest(value=value), self.assertRaises(UnsafeSourceURL):
                validate_public_url(value)


if __name__ == "__main__":
    unittest.main()
