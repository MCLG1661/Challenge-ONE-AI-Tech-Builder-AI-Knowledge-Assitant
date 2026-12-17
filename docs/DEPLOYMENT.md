# Private staging deployment

Validated baseline: PKI-016, 34 tests, Chromium, Windows real Gemini 3.6 Flash acceptance. Do not expose the existing loopback WSGI server publicly.

## Target
Single persistent Linux instance, private access initially, one application process, durable SQLite volume outside source tree, TLS reverse proxy and access gateway. The embedding model requires sufficient RAM and disk; measure actual usage before choosing a hosting tier. Static hosting alone cannot execute this Python runtime. No provider or paid plan has been selected.

## Release gates
- Production WSGI server with bounded request execution and concurrency; preserve existing local runtime.
- TLS, gateway authentication, rate limits including unauthenticated traffic, request size limits and secret injection.
- Persistent storage with restricted permissions, backup and restore rehearsal. No ephemeral database or public volume.
- Trusted synthetic documents only during staging; review provider data handling before client data.
- Verify deployment health, authenticated upload/query, denied cross-project access, restart persistence and rollback. Use Gemini 3.6 Flash, subject to quota.
- Public marketing link only after private staging acceptance; no anonymous access to document endpoints.

## Rollback
Keep the previous image/commit and a consistent database backup. Stop writes before restoring. Never overwrite the original academic application.

## Candidate server configuration
Install `requirements-pki-staging.txt` in an isolated Linux environment. Provision an existing absolute private persistent directory as PKI_DATA_DIR; inject GEMINI_API_KEY through the host secret mechanism. Start `gunicorn -c gunicorn-pki.conf.py 'prime_knowledge.staging:create_staging_app()'`. The candidate binds loopback only, one sync worker, 120-second worker timeout. Dependency lock, actual Gunicorn startup, gateway and remote smoke tests are still pending. Do not expose this port publicly.
