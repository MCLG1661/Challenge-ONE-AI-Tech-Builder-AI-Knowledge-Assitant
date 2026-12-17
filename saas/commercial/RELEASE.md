# Prime Knowledge Assistant — Commercial release checklist (PT/EN)

## Status confirmed on 17 December 2026
- Dedicated Supabase Free development project, São Paulo; isolated Streamlit app.
- Live evidence from owner: registered/confirmed sign-in, pending/approved account, admin provisioning, seven-day trial expiration; PDF extraction, retrieval with page references and generated Gemini answer using fictional input. No evidence of unrestricted customer SMTP, real original-Storage lifecycle or multi-user live isolation. Owner screenshot also shows 006 completed with billing disabled. No production use or payment activation; Starter launch price approved on 17 December 2026.
- Keep existing demonstration and PKI project unchanged.

## Deploy this additive upgrade once
Existing staging database: open its SQL editor and run the complete **`migrations/006_commercial_privacy.sql`** once. Do NOT rerun `install_dev.sql` (which is the 001–005 fresh installation). Expect `KA_COMMERCIAL_UPGRADE_OK`, billing disabled. Owner confirmed the result in the development dashboard; no rerun is required. The app checks the new RPC and retains the previous workspace if the upgrade has not yet run. No existing users, documents or trial dates are deleted or replaced. For fresh environments, run the existing atomic installer, then 006.
The upgrade adds a monthly Starter subscription workflow, an Asaas receipt ledger, suspension/resumption, privacy exports, individual history removal, a privacy request queue and grouped-citation verification.

## Commercial model
- Trial: 7 days (168 hours) from approval; provisional 30 query attempts and 5 documents.
- Starter: **R$ 39,90/month (BRL 3,990 cents), approved launch price on 17 December 2026**, with provisional 100 query attempts per period and 20 documents. Only Starter is offered initially; other tiers are future proposals. Price is a commercial decision, not evidence of market validation or sustainable provider costs.
- The chosen initial billing approach is manual reconciliation via **Asaas**, not automatic charging. Use the existing Asaas account only after the owner approves the applicable fees and terms; the Starter price is approved. Create a customer-specific invoice/charge in Asaas outside the app, confirm payer/account linkage, settled payment, amount and unique payment ID, and record the payment through the admin form. Do not rely on redirects or user-supplied receipts. Each confirmed payment ID may be recorded only once. Active paid periods are not overwritten; do not collect early renewal until an automated future-period ledger is implemented. A pause/cancellation in the app changes access, not the provider's payment or subscription operation. Manage cancellations, refunds and reconciliation at Asaas separately.
- The approved Starter price may be configured as `3990` in `ka_commercial_settings.starter_price_cents`. Keep `billing_enabled = false` in development; there is no need to run an additional staging migration just to set the price. Only after the production gate is complete and the operator authorizes receipt processing, configure the dedicated production database in one operation: `UPDATE public.ka_commercial_settings SET starter_price_cents = 3990, billing_enabled = true WHERE singleton = true;`. This is a production-only switch, not a provider charge. Do not run it now in development or use the fixture price as an offer.
- Automatic recurring billing with webhooks is a later integration (not implemented). Official Asaas documentation: https://docs.asaas.com/docs/checkout-com-assinatura-recorrente ; https://docs.asaas.com/reference/recuperar-uma-unica-cobranca. Do not grant access from checkout callbacks.

## Privacy / LGPD operational process
The app provides an authenticated queue for access/export, correction, deletion, consent withdrawal and other requests; users can view their own registration, export their own account, document metadata, excerpts, queries, usage and requests in paginated JSON, and delete their individual consultation history without refunding usage. Export does not include original binaries, Auth/provider records or billing/operational records; those requests need the authorized operator workflow. No direct administrator document access has been added.
1. Review queue daily; verify identity and request scope, record review and communicate status. No sensitive data in request notes or screenshots.
2. Fulfill data requests through authorized, isolated channels; do not export another account. For original binary export or deletion even after expiry/blocking, use an authorized storage-administration process and verify object absence before metadata deletion. Reconcile abandoned reservations/orphans. Never issue direct SQL deletes to Storage provider metadata.
3. Before full account erasure, verify legal retention requirements for invoices, payment/operational records, audit, backups and abuse controls. The current schema intentionally does not auto-delete billing records or account identities on request. No blanket declaration of immediate or complete erasure.
4. Define approved retention schedule and processor agreements, transfer safeguards, incident procedures, privacy contact, organizational identity, legitimate legal bases and legal review. ANPD information: https://www.gov.br/anpd/pt-br/assuntos/titular-de-dados/direito-dos-titulares.
5. Only mark request resolved after verified fulfillment/communication; marking status is not automatic fulfillment. Draft notices are in PRIVACY_TERMS_DRAFT.md.

## Single production gate (not a repeat of completed work)
| Remaining prerequisite | Owner decision or access |
| --- | --- |
| Dedicated operational hosting, backups and uptime | Choose approved plan after confirming free-tier limitations; do not buy automatically. |
| Transactional SMTP | Existing/new authorized email sender, SMTP configuration and deliverability/recovery test. New Supabase Free projects need custom SMTP/Send Email hook to edit templates. See https://supabase.com/docs/guides/auth/auth-email-templates and https://supabase.com/docs/guides/auth/auth-smtp. |
| LLM production usage/data handling | Confirm provider commercial data terms, billing/limits, model availability and privacy review. Free Gemini input may be used to improve provider products; only fictitious data in staging. |
| Tenant/Storage release | Run one live acceptance batch with two independent test identities, test actual Storage upload/download/delete and orphan handling. SQL fixture cannot stand in for hosted Storage service. |
| Commercial billing | Price approved (R$ 39,90/month); authorize merchant fees, terms/cancellation and accounting, perform one Asaas sandbox reconciliation before real payments. |
| Admin security and governance | MFA enforcement and verification for production operators, security review and approved privacy/terms, data retention and incident response. |
| Production launch | Create separate production configuration; only after the previous gates. No merge or production activation by this upgrade. |

## EN summary
The implemented MVP supports manual, operator-confirmed Asaas reconciliation, subscription access periods and a privacy request workflow. The approved Starter launch price is BRL 39.90/month (3,990 cents); actual billing remains default-disabled. The existing staging app remains for fictional data only. The external launch requirements above are real release gates, not completed validations. Production SMTP, original-file lifecycle, cross-account tests, provider data terms, merchant fee/terms approval and legal governance remain necessary. No automated recurring collection, provider cancellation/refunds or complete LGPD certification is claimed.
