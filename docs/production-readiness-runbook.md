# DENZA AI — production readiness runbook

## Health probes

Mount `denza.production_readiness.health_app` as a WSGI sub-application
(or adapt its two routes in the production host):

- `GET /health/live`: process liveness; does not depend on external services.
- `GET /health/ready`: returns 200 only when the minimum deployment
  configuration is valid; otherwise returns 503.

The readiness payload contains boolean checks only. It does not disclose
secret values or filesystem paths.

## Required deployment configuration

Set these values in the platform's secret/configuration manager:

- `DENZA_SESSION_SECRET`: unique random secret, at least 32 characters.
- `DENZA_PUBLIC_BASE_URL`: canonical public origin; HTTPS is required outside
  local development.
- `DENZA_MEDIA_STORAGE_ROOT`: writable persistent volume directory.

See `deploy/production.env.example` for the variable names. Never commit
real credentials or put them in frontend JavaScript.

## Storage and release checklist

1. Attach a persistent volume before enabling uploads. Container-local storage
   is not durable across replacement or rescheduling.
2. Restrict the media volume to the application service account and back it up
   according to the deployment's retention policy.
3. Terminate TLS at a trusted ingress and configure the public origin to match.
4. Configure the host's real authentication/session adapter before exposing
   private-media routes. The readiness probe validates secret presence; it
   does not create sessions or authenticate users.
5. Mount the health application and configure platform liveness/readiness
   probes against the routes above.
6. Deploy to staging first; verify account isolation, upload/download/delete,
   restart persistence, and backup restoration.
7. Keep publishing in approval/manual mode until live provider OAuth scopes
   and account ownership have been verified.
8. Roll back by restoring the prior application image and compatible database
   schema. Preserve the persistent media volume; do not delete it during rollback.

## Current implementation boundary

These probes and configuration examples are deployment safeguards, not a
completed production deployment. They do not provision cloud infrastructure,
create a durable remote object store, configure DNS/TLS, or wire the existing
application server automatically. Those actions require the target host,
credentials, and an operator-controlled deployment.
