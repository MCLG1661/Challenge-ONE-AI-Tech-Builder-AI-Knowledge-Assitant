# Prime Knowledge Assistant — Cloudflare Pages edition

This alternative keeps the existing Supabase project, Auth, RLS, quotas, documents, trial, account management, privacy and manual Asaas receipt ledger. The Streamlit DEV deployment is unchanged. Static assets are hosted by Cloudflare; the browser extracts PDF/DOCX/TXT/MD and performs bounded lexical retrieval. No document is submitted to an external generative AI service. The hosted demo's semantic model and Gemini answers are not part of this commercial build.

## Deployment (no paid plan)
Use the existing Prime Performance Cloudflare account and a **separate Pages project**, never overwrite the institutional site. Connect GitHub to `MCLG1661/Challenge-ONE-AI-Tech-Builder-AI-Knowledge-Assitant`, branch `feature/knowledge-assistant-saas-foundation`, root directory `saas/cloudflare`, build command `npm ci && npm run build`, output `dist`. Use the Free plan and do not accept an upgrade. The committed Supabase key is **publishable only**; no admin/service-role key is used. Preview builds default to development; fictional docs only. The app fails closed when environment and database release mode do not correspond.

For production, use the configured and approved Free Cloudflare Pages account. After owner authorization of the dedicated Supabase DEV-to-production conversion, verify backup/recovery, operational privacy notices/retention, tenant isolation, SMTP, verified-email administrator allowlist and two existing-project separation. Do not activate real users while those gates remain open.

Set `VITE_KA_PRODUCTION_ENABLED=true` in the production build only. The database must also have migration 007, generation and originals disabled, and matching production release mode. No third-party generative AI processing in this release. Clear the old Streamlit DEV authentication path on conversion; it intentionally cannot operate on a production-mode database.

For payment reconciliation only, configure these production server-side variables/secrets (never prefix secrets with VITE_, put them in source, send them in messages or share the CareerCompass key):
- `KA_PRODUCTION_ENABLED=true`
- `KA_ASAAS_PRODUCTION_AUTHORIZED=true`
- `KA_SUPABASE_PUBLISHABLE_KEY`: the same publishable key as in src/config.js (not service-role)
- `KA_ASAAS_PRODUCTION_API_KEY`: dedicated product key for read-only reconciliation.

The monthly R$39.90 Starter plan uses the existing merchant account; owner accepts fees charged on actual receipts, not new fixed expenses. Payment IDs are verified at the provider before ledger activation. The function does not create, modify, or refund payments. No automatic recurring billing. Keep billing disabled in the database until the commercial deployment, administrator access and credentials are authorized.

Validation commands: `npm ci && npm test && npm run build && npm audit --audit-level=moderate`. No production credentials or real payments required. Supabase migration and Python integration fixtures are already validated independently in the existing branch.

## Hosted recurring checkout (008)
The existing Asaas production key is used server-side for hosted credit-card checkout and provider verification. Existing reconciliation remains available. Apply migrations 008, 009 and 010 to the dedicated Knowledge database before deployment. The verified production administrator (no additional authenticator required, as authorized by the owner) clicks **Ativar checkout do Knowledge (sem cobrança)** once. This updates exactly one identified Knowledge webhook or creates one dedicated Knowledge webhook only when the complete provider list is empty or contains only the positively identified CareerCompass webhook. Ambiguous lists fail closed. A persistent administrator-only reservation prevents duplicate creation across concurrent requests and uncertain provider responses. No checkout is created during setup. The server derives two independent scoped credentials from its existing provider secret; only a digest of the database capability is persisted. The customer explicitly initiates a monthly Starter checkout and authenticates with Asaas. Receipt recording requires a provider-verified confirmed/received payment, matching reserved order and subscription and exact amount. The redirect does not activate access. Cancellation stops future renewal while preserving paid time. No external generation or original retention is activated.
