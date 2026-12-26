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
