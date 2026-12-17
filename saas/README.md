# Prime Knowledge Assistant SaaS — private workspace / área privada

**Development only / Apenas desenvolvimento.** This branch implements identity, approval, persistent extracted-text workspace, and feature-gated original Storage and Gemini generation. It is not deployed or production-ready. The demo (`main/streamlit_app.py`) and PKI pilot are separate and untouched.

## Architecture

- Streamlit PT/EN: independent `saas/app.py`, default Portuguese; blocks execution unless explicitly enabled.
- Supabase Auth: email/password, confirmation and recovery through emailed one-time codes. The app holds only the current access token in the Streamlit session; no shared or persisted auth client, no service-role or secret key in this slice.
- PostgreSQL: account/membership boundary; verified identities enroll as pending; only manually provisioned operators can approve/block. Access depends on live account and subscription state. Private security-definer helpers are invoked by narrow public security-invoker RPCs; `ka_private` must not be an exposed API schema.
- First approval starts a **7-day free trial (168 hours)**, as defined for the product; blocking/reapproving never restarts it. Trial/Starter values in migration 001 are provisional development limits, not pricing. Migration 003 enforces the document and query quotas in the database.
- RLS + SQL grants: read-only data for approved, entitled members; query history/usage individually scoped; cross-tenant document/chunk and uploader relationships constrained. Admin account operations are audited; the admin RPCs do not read library or query data.
- Document workspace: store authorized extracted chunks and metadata in PostgreSQL; original files are optional and disabled by default. Reuse the existing parser and retrieval code; build FAISS per query from the authorized tenant rows, with no shared/customer vector cache. Gemini is disabled by default (no generation costs or transfer of excerpts while disabled).
- Usage: initial trial is 30 local query attempts across the entire seven-day period, 5 documents; Starter is 100 attempts/period, 20 documents. These are provisional, not commercial commitments. The quota is reserved atomically before local retrieval; attempts, including failed attempts, count. Same request UUID cannot execute twice. Per-tenant 180 excerpts and 1 MB serialized extracted text cap, file limit 5 MB; count max(source bytes, extracted payload bytes) toward the plan's byte limit. A client may read its own already-authorized data by API; quotas protect the app query workflow, not all possible reads.
- Individual history records the question, status, validated source metadata and, when permitted, the generated answer. Owner deletion removes the selected extracted document, its chunks and linked consultation history; usage remains. Expired/blocked customers require a separate authorized privacy/deletion process.
- Future: commercial billing, complete privacy/admin governance, retention and deletion workflows, and provider validation. No paid services until authorized.

## Dedicated staging setup (not performed by this commit)

1. Create a new **development-only** Supabase project. No paid plan or custom email service without approval. Do not use existing project data. Use a region after reviewing privacy/data-residency requirements.
2. Dashboard → SQL Editor → New query: review and apply `migrations/001_foundation.sql` then `002_enrollment.sql`, `003_workspace.sql`, `004_originals.sql` and `005_generation.sql` **exactly once** in a clean project. All contain their own transaction; these replace the initial unexecuted draft. If an earlier version of 001 was already applied, do not rerun; reconcile first.
3. Dashboard → Authentication → Providers → Email: enable email/password, enable email confirmation, configure minimum password length 12, OTP expiry/rate limits. Dashboard → Authentication → Email Templates: set **Confirm sign up** and **Reset password** templates to display the one-time code `{{ .Token }}` instead of a clickable confirmation URL. Localized bilingual example:
   ```html
   <h2>Prime Performance Digital</h2>
   <p>Seu código de confirmação / Your verification code:</p>
   <p><strong>{{ .Token }}</strong></p>
   <p>Não compartilhe este código / Do not share this code.</p>
   ```
   Use an equivalent bilingual password-reset message for reset. Verify templates and real email delivery before enabling the app. Supabase's built-in SMTP is limited to authorized project team addresses and 2 emails/hour; external accounts need custom SMTP or email hook. Do not purchase it without approval. See [SMTP docs](https://supabase.com/docs/guides/auth/auth-smtp), [email templates](https://supabase.com/docs/guides/auth/auth-email-templates), [rate limits](https://supabase.com/docs/guides/auth/rate-limits).
4. Keep the Data API exposed schema set to `public` as needed; **never expose `ka_private`**. Enable authentication protections against abuse; review JWT TTL and sign-out semantics, enforce verified email, configure MFA for administrative accounts before any real pilot. Built-in JWTs can remain valid until expiry; blocked accounts nevertheless lose protected RLS access as soon as state changes.
5. Create a separate staging Streamlit app using this branch and `saas/app.py`. Use applicable project dependency file `saas/requirements.txt`. Locally: `python -m pip install -r saas/requirements.txt`, then `streamlit run saas/app.py` from repository root. Store settings using deployment Secrets or environment, not source:
   ```toml
   KA_STAGING_ENABLED = "true"
   SUPABASE_URL = "https://YOUR-PROJECT.supabase.co"
   SUPABASE_PUBLISHABLE_KEY = "sb_publishable_REPLACE"
   ```
   Only the public publishable key is accepted; no service role/secret keys. The dedicated staging URL must be HTTPS.
6. First register/operator email verification through the app. Dashboard → Authentication → Users: identify the verified operator UUID. Dashboard → SQL Editor: a DB administrator manually provisions the operator with `insert into public.ka_admins(user_id) values ('REPLACE_VERIFIED_OPERATOR_UUID');` Never accept admin roles from sign-up metadata and never bootstrap automatically.
7. Complete end-to-end tests on the dedicated Supabase project: signup, OTP, reset, login, pending, approve, block while signed in, verify the seven-day trial duration, reapprove without trial extension, expiry, operator authorization, cross-tenant reads and direct API writes, persistence across sessions, uploads, local retrieval, query quotas and history/deletion. No real customer data. Review admin MFA and setup, recovery abuse controls, data subject deletion, data handling and retention before any production use.

## Optional features (off until dedicated live validation)

- Originals: migration 004 reserves a random account/document-scoped path in private `ka-private`; each original reserves a separate 5 MB worst-case allocation against the plan's byte limit (in addition to extracted-text limits). No arbitrary paths, overwrites, signed links or listing. The app authenticates each upload/download/delete with the current user's JWT. It compares a downloaded SHA-256 and size before confirmation; PostgreSQL independently checks metadata owner/size, **not** binary SHA-256 (a direct RPC caller could bypass the app's checksum). Deletion first transitions state, uses Storage API and verifies metadata absence before removing document/chunks/history. Reconciliation after incomplete uploads/deletes, orphan detection, provider-enforced operation names, concurrent Storage operations and absence of broader permissive policies must be tested live; do not enable for production. No direct SQL writes to Storage metadata outside the disposable test fixture. No customer-facing download or file sharing yet.
- For test activation only, ensure the dedicated bucket is private and limited to 5 MB, verify Storage helper/policy compatibility, review the policies in Dashboard → Storage → Policies, then in SQL Editor explicitly enable the singleton `public.ka_original_settings.enabled` and set `KA_ORIGINALS_ENABLED=true` in staging Secrets. Keep disabled otherwise.
- Generation: migration 005 reserves one generation per local query, verifies consent and a server-only gateway token, re-reads only the authorized chunks, enforces global and individual UTC daily limits and the subscription-period cap under database locks. Every attempt counts, including failure; attempts retain account/user/query identifiers even after linked history removal. Successful answers are stored in individual history; numeric references are bounded to the selected excerpts, not fact-checked. A request already sent to the provider cannot be recalled on account block/deletion. Failed or denied generation returns local excerpts, not fabricated answers. No provider call or charge from this implementation's tests.
- To test generation later, explicitly obtain authorization to use the provider, review model availability, data processing/privacy and billing, configure a random 32-byte token (64 lowercase hex characters) as `KA_GENERATION_GATE_SECRET` and the API key as `KA_GEMINI_API_KEY` in platform Secrets. Set only the SHA-256 hex digest of the token in `public.ka_generation_settings.gate_sha256` via an authorized database administrator. Set a reviewed positive global daily limit (default zero), user limit and `enabled=true`, then `KA_GEMINI_ENABLED=true` in staging Secrets. Never print or commit credentials. Request-count caps do not constitute a monetary budget; verify provider-side billing limits. Consent is per question; no real customer data.

## Testing

- `python -m unittest discover -s saas/tests -v` — HTTP-client tests with fake responses, no external credentials.
- `python -m py_compile saas/auth_client.py saas/app.py` — syntax check.
- GitHub Actions `ka-saas-foundation.yml` runs both plus PostgreSQL 16 migration/RLS and concurrent quota tests with **synthetic Auth and Storage schema fixtures**. It does not test Supabase Auth, email, PostgREST, Storage API, real semantic model inference or hosted UI. See `tests/README.md`.
- The app is not connected to a Supabase project by this implementation. Live provider and browser acceptance, privacy/legal review, and independent security review remain release gates. No paid services or customer documents.

**Próxima entrega:** validar o ambiente Supabase real (Auth, Storage, RLS, SMTP, geração e consumo); evoluir retenção/privacidade e cobrança, sem contratar serviços pagos.
