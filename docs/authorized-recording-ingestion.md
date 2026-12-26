# Authorized recording ingestion

`denza.recording_clips.create_recording_clip_drafts` accepts a completed local recording only when:
- Metadata is a `RecordingMetadata` instance.
- Recording ID, owner account ID, status, media path, and selected account are bounded non-empty strings without control characters.
- The selected account exactly matches the recording owner.
- `authorized` is the literal boolean `True`.
- Status is exactly `completed` and the local media file exists.

The returned `ClipDraftBatch` remains in `approval_required` state. To render a selected candidate, call `render_recording_clip_draft` with the same recording metadata, selected account, batch, candidate index, output path, and `approved=True`. The render boundary revalidates local-file existence, owner/account equality, completion status, and literal approval. It requires both the source filename and a SHA-256 digest of the recording contents to match the batch. The digest is calculated in 1 MiB chunks when drafts are created and rechecked before rendering. Rendered output remains a local draft and is not published.

## Private media vault integration

`PrivateMediaStore.put_file` streams a completed local media file into the account-scoped vault in 1 MiB chunks, enforcing the configured maximum size while calculating SHA-256. `materialize_to_path` restores a private blob to a local working path incrementally, verifies stored size and digest before atomic placement, and removes incomplete temporary output on failure.

The recording workflow provides:
- `persist_completed_recording`: validates owner/account equality, completion, local-file existence and literal authorization; streams the recording into the vault; then stores its reference in `RecordingReferenceRegistry`. If registry insertion fails, the newly written blob is removed.
- `restore_stored_recording`: requires the owning selected account and an authorized completed reference, then verifies and materializes the recording before returning `RecordingMetadata`.
- `restore_registered_recording`: looks up a recording ID in the persistent account-scoped registry and restores it through the same ownership and integrity checks.
- `RecordingReferenceRegistry`: SQLite index with a composite (account_id, recording_id) primary key, parameterized SQL, WAL mode and synchronous FULL. References can be reopened across process instances on the same persistent volume. Registry writes also validate the vault's 32-character lowercase-hex media IDs and 64-character lowercase-hex SHA-256 digests before persisting pointers.

The registry and media vault must reside on durable mounted storage. The application must derive `selected_account_id` from a verified server-side session; never trust an account ID supplied only by a client. The SQLite registry is a local single-host persistence primitive, not a multi-replica distributed database. Concurrent multi-host production requires a shared transactional database and object storage or a shared filesystem with documented locking semantics.

This module does not record live streams, fetch remote URLs, access private feeds, or publish. Live capture, provider webhooks, production session authentication, multi-replica database wiring, backup/restore verification, and a production object-store adapter remain separate work and are not claimed as implemented.

SHA-256 is an integrity check, not a signature or proof of ownership. Explicit authorization and account ownership remain separate requirements.


## Server-side API sessions

`src/denza/session_registry.py` provides a single-host SQLite bearer-session registry. It issues high-entropy tokens, stores only SHA-256 token digests, binds each token to a validated account ID, enforces a bounded expiry, supports immediate revocation, and purges expired/revoked rows. The WSGI adapter accepts only an Authorization Bearer header; account identity is resolved from the token and never from a caller-supplied account field.

This is a reusable authentication primitive, not a complete login system. The host must issue sessions only after verifying its real user identity (for example, a completed OAuth/login flow), protect token delivery with HTTPS, and apply rate limits and secure secret handling. SQLite WAL is single-host storage; multi-replica deployments still require a shared transactional database and deployment integration.


## OAuth callback session issuance

`src/denza/oauth_session.py` adds a one-time OAuth state registry bound to the initiating browser-session identifier. State values are high entropy, stored only as SHA-256 digests, expire after a bounded interval, and are consumed once. A callback with a different browser session, expired state, or replayed state is rejected before provider exchange.

`OAuthCallbackSessionIssuer` calls an injected trusted provider adapter to exchange the authorization code and verify/map the provider's stable identity to a DENZA account. Only the returned mapped account ID is used to issue a server-side API session; caller-supplied account IDs are not accepted. The host must keep the PKCE verifier in its protected server-side login transaction and supply it to the callback. Provider token exchange, issuer/audience/signature validation, redirect URI checks, client-secret management, secure browser cookie delivery, CSRF protections beyond state binding, rate limiting, and production provider credentials remain host responsibilities. The provider adapter must not return an account ID until provider identity is cryptographically and semantically verified.


## Provider OAuth adapters

`src/denza/oauth_providers.py` implements injectable authorization-code exchange and authenticated identity lookup for Google OpenID Connect userinfo and Meta Graph `/me`. The adapter requires PKCE verifier, fixed configured redirect URI, client credentials supplied by the host, a bounded token expiry, a provider stable subject, and an account-mapping callback. It fails closed if exchange, identity lookup, subject validation, or account mapping fails. It can be passed as `exchange_and_resolve_account` to `OAuthCallbackSessionIssuer`.

These adapters have mocked HTTP contract tests only. No live Google or Meta OAuth exchange, token refresh, provider permission review, account-linking UX, or production credential storage is claimed. The host must store client secrets and provider tokens in an approved secret manager, enforce unique explicit account linking, configure exact redirect URIs and scopes, and validate provider-specific requirements before production use.


## Encrypted provider credential persistence

`src/denza/oauth_credentials.py` stores OAuth token records in an account/provider/stable-subject scoped SQLite index. Access and refresh tokens are serialized and passed to host-injected authenticated-encryption callbacks; only opaque ciphertext is stored. The module does not implement cryptography or contain keys. Production must inject a KMS/secret-manager envelope encryption adapter, use authenticated encryption, bind account/provider/subject as associated data where supported, and define key rotation and backup policies. Reads decrypt only after the exact account/provider/subject tuple matches. Revocation immediately hides the record; deletion removes the ciphertext row. Refresh-token rotation is supported by replacing the encrypted record. SQLite remains a single-host primitive; production multi-replica deployments need shared transactional storage. The included tests use a reversible test-only envelope and do not prove production encryption or live provider refresh.


## Provider token refresh and revocation

`src/denza/oauth_token_lifecycle.py` provides provider-specific token operations. Google uses its OAuth refresh-token grant and revocation endpoint. Meta uses long-lived token exchange (not a standard refresh-token grant) and the Graph API permissions-revocation endpoint. Rotated refresh tokens replace prior values; omitted refresh tokens are preserved. Returned records must be written immediately through the KMS-backed credential store. The adapter does not persist or log tokens. Tests use mocked HTTP only; live provider permissions, Meta app-mode restrictions, actual revocation behavior, and real credential rotation remain unverified. On provider revocation success, the caller must also revoke/delete the local credential record and invalidate related DENZA sessions.


## OAuth token service orchestration

`src/denza/oauth_token_service.py` connects provider adapters, the encrypted credential store, and the server-side session registry. It refreshes credentials inside a configurable expiry window and persists the returned record before handing it to callers. Provider disconnect first disables the local credential and revokes all active DENZA API sessions for that account, then attempts provider-side revocation. If the remote provider call fails, local access remains disabled and the service reports that remote revocation needs follow-up. This account-wide session invalidation intentionally signs the account out of all active sessions. Tests use injected mock adapters and test-only byte transforms; production KMS, provider credentials, and live provider behavior remain host integration requirements.


## OAuth cryptographic verification and KMS context binding

The OAuth provider adapter now requires a host-injected provider identity verifier. For Google, the verifier must perform local ID-token signature validation using Google's published JWKS (not the debugging tokeninfo endpoint), and validate issuer, audience, expiry, and the cryptographic algorithm before returning claims; the adapter independently checks issuer, exact client audience, expiry, and that the ID-token subject equals the authenticated userinfo subject. For Meta, the verifier must validate the access token using the official token-debugging flow and return normalized metadata; the adapter checks `is_valid`, app ID, user ID equality with the authenticated `/me` response, and expiry. These callbacks are security-critical host integrations, not mocked cryptography supplied by this repository. Google OIDC nonce generation, digest persistence, callback binding, and claim comparison are implemented by `OAuthStateRegistry.create_login` and the provider adapter; the host must include the returned raw nonce in the authorization request and pass it unchanged to the callback.

The credential store's KMS callbacks now receive canonical associated data containing the exact account ID, provider, and provider subject on both encryption and decryption. Production adapters must cryptographically authenticate this context so ciphertext copied between account/provider/subject rows cannot be decrypted under a different identity. The store also attempts restrictive permissions on its SQLite database and WAL/SHM sidecars; parent directory permissions remain the primary protection while files are open. Tests use a reversible transform only and do not prove authenticated encryption.


Disconnect handling also attempts server-session invalidation and credential-row revocation independently. If one local persistence operation fails, the service still attempts the other and reports an incomplete local disconnect rather than proceeding to remote provider revocation. Operators must treat this error as an incident requiring reconciliation; the code cannot guarantee that both independent SQLite stores are writable during a storage failure.


## OIDC nonce binding

`OAuthStateRegistry.create_login(browser_session_id)` creates a high-entropy state/nonce pair and stores only their SHA-256 digests, bound to the initiating browser session and expiry. `OAuthCallbackSessionIssuer.complete` requires the nonce for these transactions, validates it before provider exchange, and passes it to the provider verifier. The Google adapter requires the verified ID-token nonce claim to match the transaction nonce. State-only transactions remain available for non-OIDC providers through `create`; Google OIDC login must use `create_login`. Existing state databases are migrated by adding a nullable nonce digest column. Tests exercise mismatched nonce rejection and successful one-time consumption. Production still requires the host to include the nonce in the authorization request and keep the raw value only in the initiating server-side login transaction.


Google OIDC validation additionally accepts the standard string or array form of `aud`, requires the configured client ID to be present, and validates `azp` when supplied (and requires it for multi-audience tokens). The one-time login transaction stores only SHA-256 digests of state and nonce; the callback requires the same browser binding and nonce before consuming the transaction. A nonce mismatch leaves the transaction available for a valid callback until expiry. Host wiring must use `create_login()` for Google OIDC and pass both values through the callback; state-only `create()` is retained only for OAuth providers that do not issue OIDC ID tokens.


## Built-in OAuth identity verifiers

`src/denza/oauth_identity_verifiers.py` now provides:
- `GoogleOIDCIdentityVerifier`: PyJWT signature verification using Google's JWKS, RS256-only algorithm allowlisting, exact audience, accepted Google issuers, required expiry/issued-at/subject/audience/issuer claims, and bounded clock leeway. PyJWT's JWKS client caches the key set and can refresh it for key rotation.
- `MetaAccessTokenVerifier`: calls Meta's official `debug_token` endpoint using the app access token, then checks validity, app ID, user ID against the authenticated `/me` identity, and expiry.

The host can inject these callables into `OAuthProviderAdapter`. Example wiring:

```python
from requests import Session
from denza.oauth_identity_verifiers import GoogleOIDCIdentityVerifier, MetaAccessTokenVerifier
from denza.oauth_providers import OAuthProviderAdapter

http = Session()
google = OAuthProviderAdapter(
    "google", client_id=google_client_id, client_secret=google_client_secret,
    redirect_uri=google_redirect_uri, account_mapper=account_mapper,
    http_session=http, identity_verifier=GoogleOIDCIdentityVerifier(),
)
meta = OAuthProviderAdapter(
    "meta", client_id=meta_app_id, client_secret=meta_app_secret,
    redirect_uri=meta_redirect_uri, account_mapper=account_mapper,
    http_session=http,
    identity_verifier=MetaAccessTokenVerifier(app_secret=meta_app_secret, http_session=http),
)
```

`PyJWT[crypto]` is now a runtime dependency for the Google verifier. These verifiers have deterministic unit tests; live Google JWKS retrieval, Meta app configuration, provider scopes, and real account-linking credentials still require host configuration and live integration verification.


OAuth state consumption now acquires a SQLite `BEGIN IMMEDIATE` write reservation before checking and deleting a state/nonce transaction. This serializes concurrent callback attempts on the single-host SQLite registry so only one callback can consume a given state. Concurrency tests cover both state-only and OIDC state/nonce flows. This guarantee applies to the configured single SQLite database/host; it is not a substitute for a shared transactional store in multi-replica deployments.

OAuth state storage also applies restrictive `0600` permissions to its SQLite database and WAL/SHM sidecars after connections close. The parent directory is kept at `0700`; filesystem/platform behavior can still vary, so production deployment must verify effective ownership and permissions on its mounted volume.

## Explicit OAuth account linking

`src/denza/oauth_account_links.py` provides a persistent provider-subject to DENZA-account registry. A provider identity can belong to only one DENZA account, and a DENZA account can link at most one identity per provider. Linking requires the literal boolean `consented=True`; email is never used to infer or automatically create a link. The registry serializes link creation with SQLite `BEGIN IMMEDIATE` and enforces uniqueness in the database, including under concurrent requests. The host must call `link()` only after authenticating the existing DENZA account and presenting a clear provider-link consent action; it must not expose a client-controlled account ID as authorization. `unlink()` is account/provider/subject scoped. This remains a single-host SQLite primitive; multi-replica deployments need a shared transactional store. Tests cover consent, stable-subject resolution, email non-linking, provider/account uniqueness, persistence, unlink isolation, and concurrent link races.


## WSGI private-media upload memory bound

The `PrivateMediaAPI` upload route now reads the declared, storage-bounded request body in chunks of at most 1 MiB into a private temporary file, fsyncs the spool, and hands the file path to `PrivateMediaStore.put_file()` for incremental hashing and durable vault placement. The temporary upload is removed on success and handled error paths. This avoids retaining the full incoming video in the WSGI worker's memory. The request still requires a valid bounded `Content-Length`; chunked transfer without a known length is not accepted by this WSGI endpoint. Configure the host's temporary filesystem capacity and request timeout in addition to the media vault volume.


Private-media downloads use an integrity-verified immutable snapshot: the vault hashes and copies the source incrementally into a spooled temporary file (1 MiB in-memory threshold, spilling larger media to temporary disk) before returning it. The WSGI response then yields at most 1 MiB per chunk and closes the snapshot when iteration completes or the client disconnects. HEAD requests verify metadata/content but do not return the body. This avoids full-video RAM buffering and prevents a source-file mutation between verification and response delivery. The verification pass adds one sequential read and temporary-disk usage for large media; configure the host temporary filesystem capacity and use durable local vault storage with predictable read performance.


The download path validates persisted metadata types, digest format, positive byte length, and a strict MIME-token format before using metadata in HTTP response headers. Malformed or header-injection content types fail closed rather than being reflected into the WSGI response.
