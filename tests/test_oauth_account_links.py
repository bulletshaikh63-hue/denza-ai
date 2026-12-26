import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from denza.oauth_account_links import OAuthAccountLinkError, OAuthAccountLinkRegistry


class OAuthAccountLinkRegistryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "account-links.sqlite3"
        self.now = [1_800_000_000]
        self.links = OAuthAccountLinkRegistry(self.path, clock=lambda: self.now[0])

    def test_requires_literal_explicit_consent(self):
        for consent in (False, None, 1, "true"):
            with self.subTest(consent=consent):
                with self.assertRaises(OAuthAccountLinkError):
                    self.links.link("account-A", "google", "google-subject-A", consented=consent)

    def test_links_and_resolves_stable_provider_subject(self):
        self.links.link("account-A", "google", "google-subject-A", consented=True)
        self.assertEqual(
            self.links.resolve("google", "google-subject-A", "changed@example.test"),
            "account-A",
        )
        self.assertEqual(
            self.links.mapper("google", "google-subject-A", None),
            "account-A",
        )

    def test_email_is_never_used_for_automatic_linking(self):
        with self.assertRaises(OAuthAccountLinkError):
            self.links.resolve("google", "unlinked-subject", "known@example.test")

    def test_provider_identity_cannot_be_linked_to_two_accounts(self):
        self.links.link("account-A", "google", "google-subject-A", consented=True)
        with self.assertRaises(OAuthAccountLinkError):
            self.links.link("account-B", "google", "google-subject-A", consented=True)
        self.assertEqual(self.links.resolve("google", "google-subject-A"), "account-A")

    def test_account_cannot_link_two_identities_for_same_provider(self):
        self.links.link("account-A", "google", "google-subject-A", consented=True)
        with self.assertRaises(OAuthAccountLinkError):
            self.links.link("account-A", "google", "google-subject-B", consented=True)

    def test_same_link_is_idempotent(self):
        self.links.link("account-A", "meta", "meta-subject-A", consented=True)
        self.links.link("account-A", "meta", "meta-subject-A", consented=True)
        self.assertEqual(self.links.resolve("meta", "meta-subject-A"), "account-A")

    def test_links_are_provider_scoped_and_persist_across_instances(self):
        self.links.link("account-A", "google", "shared-subject", consented=True)
        self.links.link("account-A", "meta", "shared-subject", consented=True)
        reopened = OAuthAccountLinkRegistry(self.path, clock=lambda: self.now[0])
        self.assertEqual(reopened.resolve("google", "shared-subject"), "account-A")
        self.assertEqual(reopened.resolve("meta", "shared-subject"), "account-A")

    def test_unlink_requires_exact_account_provider_subject(self):
        self.links.link("account-A", "google", "google-subject-A", consented=True)
        self.assertFalse(self.links.unlink("account-B", "google", "google-subject-A"))
        self.assertTrue(self.links.unlink("account-A", "google", "google-subject-A"))
        self.assertFalse(self.links.unlink("account-A", "google", "google-subject-A"))
        with self.assertRaises(OAuthAccountLinkError):
            self.links.resolve("google", "google-subject-A")

    def test_concurrent_link_attempts_cannot_claim_one_provider_identity_twice(self):
        def link(account):
            try:
                self.links.link(account, "google", "same-provider-subject", consented=True)
                return "linked"
            except OAuthAccountLinkError:
                return "rejected"
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(link, [f"account-{i}" for i in range(8)]))
        self.assertEqual(results.count("linked"), 1)
        self.assertEqual(results.count("rejected"), 7)
        self.assertIn(self.links.resolve("google", "same-provider-subject"),
                      [f"account-{i}" for i in range(8)])

    def test_concurrent_links_cannot_claim_two_provider_identities_for_one_account(self):
        def link(subject):
            try:
                self.links.link("account-A", "meta", subject, consented=True)
                return "linked"
            except OAuthAccountLinkError:
                return "rejected"
        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(link, [f"meta-subject-{i}" for i in range(8)]))
        self.assertEqual(results.count("linked"), 1)
        self.assertEqual(results.count("rejected"), 7)

    def test_resolve_rejects_malformed_lookup_inputs(self):
        for provider, subject in (([], "subject"), ("unknown", "subject"),
                                  ("google", "bad\nsubject"), ("google", "")):
            with self.subTest(provider=provider, subject=subject):
                with self.assertRaises(ValueError):
                    self.links.resolve(provider, subject)
    def test_rejects_invalid_account_provider_and_subject(self):
        invalid = (
            ("../account", "google", "subject"),
            ("account-A", "unsupported", "subject"),
            ("account-A", "google", "bad\nsubject"),
            ("account-A", "google", ""),
        )
        for account, provider, subject in invalid:
            with self.subTest(account=account, provider=provider, subject=subject):
                with self.assertRaises(ValueError):
                    self.links.link(account, provider, subject, consented=True)


if __name__ == "__main__":
    unittest.main()
