# Prime Knowledge Assistant SaaS — enrollment foundation / base de cadastro

**Development only / Apenas desenvolvimento.** This branch implements identity and approval, not a working document SaaS. The demo (`main/streamlit_app.py`) and PKI pilot are separate and untouched.

## Architecture

- Streamlit PT/EN: independent `saas/app.py`, default Portuguese; blocks execution unless explicitly enabled.
- Supabase Auth: email/password, confirmation and recovery through emailed one-time codes. The app holds only the current access token in the Streamlit session; no shared or persisted auth client, no service-role or secret key in this slice.
- PostgreSQL: account/membership boundary; verified identities enroll as pending; only manually provisioned operators can approve/block. Access depends on live account and subscription state. Private security-definer helpers are invoked by narrow public security-invoker RPCs; `ka_private` must not be an exposed API schema.
- First approval starts a **7-day free trial (168 hours)**, as defined for the product; blocking/reapproving never restarts it. Trial/Starter limits in migration 001 are placeholders, not pricing or enforced quotas.
- RLS + SQL grants: read-only data for approved, entitled members; query history/usage individually scoped; cross-tenant document/chunk and uploader relationships constrained. Admin account operations are audited; the admin RPCs do not read library or query data.
- Future: persist authorized originals in private Storage and chunks in Postgres; reuse account-scoped FAISS and Gemini; enforce atomic query/storage limits before work; record consent; add complete history, admin governance, billing and LGPD controls. No documents can be uploaded in this slice.

## Dedicated staging setup (not performed by this commit)

1. Create a new **development-only** Supabase project. No paid plan or custom email service without approval. Do not use existing project data. Use a region after reviewing privacy/data-residency requirements.
2. Dashboard → SQL Editor → New query: review and apply `migrations/001_foundation.sql` then `002_enrollment.sql` **exactly once** in a clean project. Both contain their own transaction; these replace the initial unexecuted draft. If an earlier version of 001 was already applied, do not rerun; reconcile first.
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
7. Complete end-to-end tests on the dedicated Supabase project: signup, OTP, reset, login, pending, approve, block while signed in, verify the seven-day trial duration, reapprove without trial extension, expiry, operator authorization, cross-tenant reads and direct API writes. No real customer data. Review admin MFA and setup, recovery abuse controls, data subject deletion, data handling and retention before any production use.

## Testing

- `python -m unittest discover -s saas/tests -v` — HTTP-client tests with fake responses, no external credentials.
- `python -m py_compile saas/auth_client.py saas/app.py` — syntax check.
- GitHub Actions `ka-saas-foundation.yml` runs both plus real PostgreSQL 16 migration/RLS tests with **synthetic Auth and Storage schema fixtures**. It does not test Supabase Auth, email, PostgREST, Storage API or hosted UI. See `tests/README.md`.
- The app is not connected to a Supabase project by this implementation. Live provider and browser acceptance, privacy/legal review, and independent security review remain release gates. No paid services or customer documents.

**Próxima entrega:** persistência de documentos, controle transacional de consumo e integração RAG por cliente, depois de validar a identidade e o isolamento no ambiente de desenvolvimento.
