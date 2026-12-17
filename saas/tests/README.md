# SaaS validation gates

## Automated in this branch
- HTTP adapter unit tests: valid/invalid configuration, no privileged key, strict HTTPS origin, no redirects, login and identity revalidation, confirmation/recovery OTP, password validation, error redaction, no anonymous RPC, scoped enrollment and admin actions. Mocked provider; not live.
- Workspace unit tests: upload extraction uses fresh rows, validation, reservation before retrieval, no reuse of vectors, denied reservation, cross-tenant result rejection, completion fail-closed and failure accounting. Mocked retrieval.
- Python application syntax compilation.
- PostgreSQL 16 disposable **fixture**: apply the foundation migrations against minimal synthetic Auth/Storage schemas, set mock JWT subject, verify no anonymous privileges, unverified enrollment denied, idempotent pending enrollment, direct writes denied, admin-only approvals, audit trail, A/B isolation including same content hash, cross-tenant FK, immediate blocking, exact seven-day trial duration, trial expiry, no reset of trial. The SQL fixture must never be executed on a hosted/production project.

- Workspace SQL fixture: persisted excerpts, duplicate hash handling, cross-tenant API denial, source ownership and metadata, quota reservation, retry/failure accounting, deletion and retained consumption, status checks. Separate concurrent PostgreSQL sessions verify exactly one reservation succeeds with one unit remaining.

- Original/generation unit tests: path scope, checksum/confirmation order, failure handling, no provider without consent and reservation, source payload, bounded citations and fail-closed completion. No provider calls.
- Original/generation SQL fixture: default-disabled gates, synthetic Storage metadata policies, cross-tenant path denial and deletion sequence, generation consent/gateway credential, source isolation, quota and retained attempts. Storage operation names are simulated.

## Live staging required (not covered by the fixture)
- Supabase/PostgREST exact RPC compatibility, real Auth and OTP email confirmation/recovery, token lifetime/revocation and browser UX PT/EN.
- Verify RLS via the actual Data API using two separately signed-in accounts; verify the actual Storage API policies, operation helpers, authenticated downloads, incomplete-upload reconciliation, orphan detection and races. The mock is not the real Storage service.
- Operator approval authorization, current identity revalidation, audit privacy, MFA and abuse protections.
- Live persistence, parsing and semantic inference, Data API compatibility, tenant retrieval, individual history and atomic quotas; original file Storage and LLM generation are feature-gated; production cost controls and monetary budgets are not validated.
- Retention, export/deletion, backup/recovery, data protection assessment and no sensitive logs. Preserve current demo and PKI pilot.
- No real data before live validation, independent review and production authorization.
