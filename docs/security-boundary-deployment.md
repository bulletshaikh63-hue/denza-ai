# DENZA WSGI security boundary

`denza.security_middleware.SecurityMiddleware` is an opt-in WSGI wrapper.
Mount it around the authenticated application at the outer request boundary:

```python
from denza.security_middleware import SecurityMiddleware

application = SecurityMiddleware(
    application,
    max_body_bytes=25 * 1024 * 1024,
    allowed_hosts={"app.example.com"},
    allowed_origins={"https://app.example.com"},
    require_https=True,
)
```

Configure exact host and origin allowlists for each environment. Do not use
wildcards for production. If the app is behind a reverse proxy, configure the
trusted ingress/server to set `wsgi.url_scheme=https`; this middleware
intentionally does not trust arbitrary `X-Forwarded-Proto` values.

Protections include HTTPS enforcement, host validation, origin allowlisting,
content-length validation, request-size rejection, server-generated request
IDs, standard browser security headers, and no-store on private media routes.

This is a reusable boundary component, not an automatic integration. The
deployment must mount it around the real WSGI application and configure the
correct host/origin values. Authentication and CSRF policy remain the
responsibility of the host session/authentication layer.


## OAuth production integration checklist

The repository contains reusable OAuth building blocks, but the deployment must wire them into the real application request lifecycle. Do not describe OAuth as live until every item below is completed and exercised against provider-owned test applications.

1. **Provision provider apps:** Configure Google OIDC and Meta app IDs/secrets, exact HTTPS redirect URIs, least-privilege scopes, consent-screen/app-mode requirements, and approved production domains. Keep secrets in the deployment secret manager, never in source or browser storage.
2. **Start a login transaction:** Generate a cryptographically random PKCE verifier/challenge and bind the verifier to a secure, HttpOnly, SameSite browser session. For Google, call `OAuthStateRegistry.create_login(browser_session_id)` and include the returned nonce in the OIDC authorization request. For Meta, use the state-only flow if no OIDC nonce is issued.
3. **Complete the callback:** Validate exact redirect/callback route and browser session, consume state once, and pass the stored PKCE verifier and nonce into `OAuthCallbackSessionIssuer.complete`. Use `GoogleOIDCIdentityVerifier` and `MetaAccessTokenVerifier` with fixed configured client IDs and secrets. Never accept account IDs, provider subjects, redirect URIs, or verifier callbacks from the browser.
4. **Explicitly link identities:** The first provider login must not silently create a DENZA account link. Authenticate the existing DENZA account, show a clear consent action, and call `OAuthAccountLinkRegistry.link(authenticated_account_id, provider, verified_subject, consented=True)`. The adapter's `account_mapper` must be the registry's `mapper`; unlinked identities fail closed. Do not use email matching as an account-linking shortcut.
5. **Issue and protect sessions:** Only after verified identity resolution should the callback issuer create a DENZA session. Deliver the raw session token only through a secure HTTPS response/cookie with HttpOnly, Secure and appropriate SameSite attributes. Add CSRF protection to state-changing cookie-authenticated routes, login rate limits, audit events without tokens, and session rotation/revocation policy.
6. **Persist provider credentials:** Use a production authenticated-encryption/KMS adapter implementing the associated-data contract (account ID, provider, provider subject). Configure key rotation, backup protection, database ownership/permissions, retention, and restore drills. The test XOR transform is not encryption.
7. **Verify live behavior:** Test successful login/link, unlinked identity rejection, cross-account link rejection, wrong browser, replayed state, mismatched nonce, invalid signatures/tokens, expired tokens, provider disconnect, local session invalidation, and remote revocation. Record provider responses and exact app mode/scopes without recording credentials.

### Current boundary

The GitHub CI suite verifies unit/contract behavior with mocked provider HTTP and test-only credential transforms. It does not establish that the production dashboard/backend mounts these classes, that a real cookie/session delivery path exists, or that Google/Meta app credentials and permissions are configured. The current legacy publishing environment variables (`YOUTUBE_REFRESH_TOKEN`, `IG_ACCESS_TOKEN`, `IG_USER_ID`) are not automatically migrated into this OAuth session/account-link system. Treat production OAuth and legacy publishing as separate integrations until the host application explicitly connects them.
