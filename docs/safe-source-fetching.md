# Safe research-source fetching

DENZA accepts RSS feed URLs from configuration and reads article pages to
extract Open Graph metadata. These are outbound network requests and must not
reach private infrastructure.

## Enforced request policy

The `denza.safe_fetch` client applies the following checks:

- HTTP and HTTPS only; credentials, control characters, backslashes and
  non-standard ports are rejected.
- Localhost, local/internal suffixes, loopback, private, link-local and other
  non-global IP destinations are rejected.
- DNS answers are inspected; mixed public/private answers fail closed.
- Optional host allowlisting supports exact domains and their subdomains.
- Redirects are disabled in the HTTP client and followed manually.
- Every redirect destination is validated again, including host allowlisting.
- Redirect hops, request timeout, response body size and declared content
  length are bounded.
- Response content types can be restricted by caller.
- RSS and Open Graph requests use this common boundary.

## Optional production host allowlist

Set `DENZA_SOURCE_ALLOWED_HOSTS` to a comma-separated list of trusted domains,
for example `news.google.com,example.org`. Entries match the exact domain and
its subdomains; a deceptive suffix such as `example.org.attacker.test` does
not match. Leave it unset only when the product intentionally accepts arbitrary
public RSS sources.

RSS requests accept RSS/Atom/XML/plain-text media types. Open Graph extraction
accepts HTML and XHTML only.

## Deployment requirements and limitations

DNS validation is defense in depth, not a complete defense against DNS
rebinding because the HTTP transport may perform a separate DNS lookup when
opening the connection. Production deployments MUST also enforce outbound
network egress rules that deny private, loopback, link-local, and cloud
metadata-service ranges, or use a trusted egress proxy that performs equivalent
destination pinning and filtering.

Use a firewall/security-group policy in addition to this application layer.
The current helper does not make media thumbnail URLs safe to download; any
future image/media downloader must use the same validated egress boundary.
