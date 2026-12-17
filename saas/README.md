# Prime Knowledge Assistant SaaS — isolated foundation

**Status: design + initial database migration only. NOT a functioning multi-tenant SaaS.**

The original Streamlit demo remains `streamlit_app.py` on `main`; this directory is a separate commercial development track. The pre-existing Prime Knowledge Intelligence draft PR is not part of this migration.

## Architecture

- **UI:** Streamlit PT/EN, new `saas/app.py` after authentication and persistence adapters are implemented.
- **Identity:** Supabase Auth email/password, recovery and email verification. All registrations start pending approval; registration must not automatically grant account access.
- **Tenant model:** `ka_accounts` is the customer boundary, `ka_memberships` maps identities to tenants. Approval is explicit; blocked tenants fail authorization checks.
- **Data:** Supabase Postgres (metadata, text chunks, history, usage) + private Storage (original documents and later per-account FAISS artifacts). Never load or deserialize an index from another account. Never trust a tenant ID from a widget without checking current authenticated membership.
- **RAG:** reuse `knowledge_search.py` after extracting account-scoped ingestion/retrieval interfaces. Restrict all queries to the authenticated account. Encrypt sensitive data in transit, control logs, audit access, and define deletion/retention policies.
- **Gemini:** server-side key only; ask for explicit consent before transmitting question and snippets. Enforce quotas atomically before invoking paid model calls; record usage without logging document contents.
- **Payments:** database-ready subscription states, no gateway or price commitment. Provider integration and webhook verification are future gates, not currently active.
- **Admin:** administrative functions must use separately authenticated server-side authorization, with auditable account approvals/blocks. The `ka_admins` table is not used as a permissive client RLS shortcut.

## Required deployment steps (NOT completed)

1. Create a **separate** Supabase project on Free plan if appropriate and review current Free quotas.
2. Review `migrations/001_foundation.sql` with a database/security reviewer, then apply it in this new project's SQL editor.
3. Configure auth email confirmations and password recovery redirect URLs for a separate staging app.
4. Configure **server-only** keys in platform secrets; never commit them. A secret key can bypass RLS, so authorization checks remain essential server-side.
5. Build and test tenant-aware authentication, approved/blocked transitions, storage operations, history, quotas, and admin panel, then enable the commercial UI.
6. Execute negative isolation tests (two accounts, same document name/hash, cross-account reads and writes, blocked users, quotas, recovery) before any real customer data.
7. Complete privacy notices, retention/deletion flows, threat modeling, backups and LGPD assessment before production.

## Threat model / migration caveats

- The initial migration deliberately grants **read-only** client access to approved tenants; there are **no client write policies**, and account enrollment and management must go through trusted, authenticated backend functions with explicit tenant checks.
- `ka_admins` deliberately has no client read policy. Creating the first admin requires an authorized server-side operation.
- Storage bucket is private with no direct end-user policies yet. Access must be mediated by checked server operations or tightly scoped signed URLs.
- The SQL here establishes foundations; it does not yet enforce atomic quotas, expiry, retention, audit logging, or authorization for server-side writes. Do not treat it as a production security sign-off.
- Trial values and Starter values are **noncommercial placeholders for testing**, not pricing or contractual commitments.
- Do not modify production/demo secrets, provision paid services, or merge into `main` without tests and review.

## Verification

Schema review and SQL execution are pending. No Supabase project was provisioned and no real database tests are claimed.
