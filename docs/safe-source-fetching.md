# Safe research-source fetching

DENZA accepts RSS feed URLs from its configuration and reads article pages to
extract Open Graph metadata. These are outbound network requests, so they must
not be allowed to reach private infrastructure.

The `denza.safe_fetch` client applies these controls:

- HTTP and HTTPS only; credentials and non-standard ports are rejected.
- Localhost names and non-global IP addresses are rejected.
- DNS answers are checked; a hostname with any non-public answer is rejected.
- Redirects are disabled in the HTTP client and followed manually.
- Every redirect destination is validated before another request is made.
- Redirect hops, request timeout, and response body size are bounded.
- RSS and Open Graph fetches use the same client.

## Operational notes

- Configure only trusted RSS providers where possible.
- A DNS lookup check is a defense-in-depth control, not a substitute for
  network-level egress restrictions. Production deployments should also block
  private, loopback, link-local, and metadata-service ranges at the network layer.
- Use an outbound proxy or firewall policy when deploying in cloud environments.
- The fetch client deliberately fails closed if DNS cannot be resolved.
- These controls do not validate media URLs at render time; any future media
  downloader must use the same safe-fetch boundary before making requests.
