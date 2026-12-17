# SaaS validation gates

## Automated in this branch
- HTTP adapter unit tests: valid/invalid configuration, no privileged key, strict HTTPS origin, no redirects, login and identity revalidation, confirmation/recovery OTP, password validation, error redaction, no anonymous RPC, scoped enrollment and admin actions. Mocked provider; not live.
- Python application syntax compilation.
- PostgreSQL 16 disposable **fixture**: apply both migrations against minimal synthetic Auth/Storage schemas, set mock JWT subject, verify no anonymous privileges, unverified enrollment denied, idempotent pending enrollment, direct writes denied, admin-only approvals, audit trail, A/B isolation including same content hash, cross-tenant FK, immediate blocking, exact seven-day trial duration, trial expiry, no reset of trial. The SQL fixture must never be executed on a hosted/production project.

## Live staging required (not covered by the fixture)
- Supabase/PostgREST exact RPC compatibility, real Auth and OTP email confirmation/recovery, token lifetime/revocation and browser UX PT/EN.
- Verify RLS via the actual Data API using two separately signed-in accounts; storage bucket is private but Storage API policies/operations have not been implemented.
- Operator approval authorization, current identity revalidation, audit privacy, MFA and abuse protections.
- Document persistence and uploads, per-tenant retrieval, source authenticity, individual history, enforced atomic quotas, failure reconciliation and external-generation consent (all pending).
- Retention, export/deletion, backup/recovery, data protection assessment and no sensitive logs. Preserve current demo and PKI pilot.
- No real data before live validation, independent review and production authorization.
