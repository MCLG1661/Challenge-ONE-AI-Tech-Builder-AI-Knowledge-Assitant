# SaaS validation gates

## Automated in this branch
- HTTP adapter unit tests: valid/invalid configuration, no privileged key, strict HTTPS origin, no redirects, login and identity revalidation, confirmation/recovery OTP, password validation, error redaction, no anonymous RPC, scoped enrollment and admin actions. Mocked provider; not live.
- Workspace unit tests: upload extraction uses fresh rows, validation, reservation before retrieval, no reuse of vectors, denied reservation, cross-tenant result rejection, completion fail-closed and failure accounting. Mocked retrieval.
- Python application syntax compilation.
- PostgreSQL 16 disposable **fixture**: apply both migrations against minimal synthetic Auth/Storage schemas, set mock JWT subject, verify no anonymous privileges, unverified enrollment denied, idempotent pending enrollment, direct writes denied, admin-only approvals, audit trail, A/B isolation including same content hash, cross-tenant FK, immediate blocking, exact seven-day trial duration, trial expiry, no reset of trial. The SQL fixture must never be executed on a hosted/production project.

- Workspace SQL fixture: persisted excerpts, duplicate hash handling, cross-tenant API denial, source ownership and metadata, quota reservation, retry/failure accounting, deletion and retained consumption, status checks. Separate concurrent PostgreSQL sessions verify exactly one reservation succeeds with one unit remaining.

## Live staging required (not covered by the fixture)
- Supabase/PostgREST exact RPC compatibility, real Auth and OTP email confirmation/recovery, token lifetime/revocation and browser UX PT/EN.
- Verify RLS via the actual Data API using two separately signed-in accounts; storage bucket is private but Storage API policies/operations have not been implemented.
- Operator approval authorization, current identity revalidation, audit privacy, MFA and abuse protections.
- Live persistence, parsing and semantic inference, Data API compatibility, tenant retrieval, individual history and atomic quotas; original file Storage, LLM generation/consent and production cost controls remain unimplemented.
- Retention, export/deletion, backup/recovery, data protection assessment and no sensitive logs. Preserve current demo and PKI pilot.
- No real data before live validation, independent review and production authorization.
