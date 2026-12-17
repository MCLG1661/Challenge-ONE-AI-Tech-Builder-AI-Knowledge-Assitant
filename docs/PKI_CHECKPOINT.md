# Prime Knowledge Intelligence — PKI-002

Date: 2026-12-09
Baseline: `15a44215bbb3ec0acf582e7bb067a50350817104` (main).

## Evidence
README and Challenge_Alura_Agente.py inspected; no open PRs at baseline. Historical validation covered Drive ingestion, deduplication, persistence and UI clearing. Runtime has not been revalidated. Feature branch created from baseline.

## Scope
Preserve academic application and existing data. Develop independent modules before integration. First deliverable: operational memory with project-scoped decisions, checkpoints and pending tasks, using standard-library SQLite and explicit provenance. Next: portable RAG, safe persistence, citation validation, access control, deployment and integrated acceptance.

## Risks
Legacy pickle requires trusted inputs; shared admin base lacks isolation; multi-file persistence is non-atomic; unrestricted folder input; no relevance threshold; concurrent deduplication race. Do not expose legacy application to untrusted users.

## Acceptance gates
Unit tests, integration tests, legacy regression, actual Gemini/embedding execution, authentication and isolation tests, deployment smoke test. Record actual results and commit IDs. No production merge before applicable gates pass. No confidential data in public repository.

## Status
Static audit and branch creation complete. Runtime baseline, implementation and deployment pending.

## Implementation update
PR #4 opened as draft. Commits: 59b4efea (SQLite memory), b1ac0c63 (unit tests), c6388c7e (CI). No original files changed. Workflow lookup for c6388c7e returned no runs for push or pull_request; tests not yet confirmed. Project filtering is not authorization. No merge or deployment. Next gate: execute tests, then portable RAG and integration.

## PKI-003
Memory CI verified at 0fcb551: push run 48309176124 and PR run 48309186534 succeeded; job 148321493139 logs show 3 tests passed in 0.042s, Python 3.11.18. Node 20 action deprecation warning noted.
Portable orchestration added (2e357f4), five RAG unit tests (1dd47a6), injectable FAISS/Gemini adapters (fef740f). Citation IDs are structurally validated, not semantic entailment. Threshold requires calibration. Provider execution and new CI results pending. Legacy remains untouched; no merge/deploy.

## PKI-004
PKI-003 CI verified: run 48309926245, job 148324068045, eight tests passed in 0.071s. Added SQLite document store (3a6b873), four store tests (2c1c63f), combined retrieval service (10759f5), two integration tests with fake providers (af415a3). Document versions are keyed by project/name/content digest; repeated historical content is deduplicated, not reactivated. Current snapshots use latest inserted version. No pickle or legacy migration. Project filtering is not authorization. Ranking currently scans all project chunks; production scale and real providers pending. New CI evidence pending. No merge/deploy.

PKI-004 validation: push run 48311648564 at 9cdd19a completed successfully; logs show 14 tests passed in 0.055s, including concurrent deduplication and combined retrieval with fake providers. Real provider and legacy runtime acceptance remain pending.

## PKI-005
Added authorization facade (de79a4f), five tests (f3f2f26), security model (e7a4bbd). Reader/editor/owner roles, administrative bootstrap, grant/revoke and authorization audit. Authentication still required; actor must be trusted. Audit is not tamper-proof and records authorization, not completion. In-flight revocation limitation documented. CI pending. No merge/deploy.

PKI-005 validation: run 48312527688 at 519c5f2 succeeded; logs confirm 19 tests passed in 0.140s. Authentication and endpoint integration remain pending.

## PKI-006
Added hashed expiring bearer credentials (642c55c), WSGI JSON API (1252401), five API integration tests (e7f1a57). Actor derived from token, not request body. Administrative provisioning only; no public token issuance. API limits body size and rejects unexpected fields. Real providers, runtime server, TLS, rate limits, UI and deployment pending. CI pending. No merge/deploy.

PKI-006 validation: push run 48312915946 at 7df8800 succeeded; logs confirm 24 tests passed in 0.485s. API exercised in-process with real SQLite and simulated generation/ranking; network server and real provider acceptance remain pending.

## PKI-007
Added loopback runtime and administrative CLI (51b52d2), browser workspace (61cad28), HTTP smoke test (2780c82), pilot guide (a05a62d). UI accepts TXT/MD or extracted text; native PDF/DOCX not implemented. Runtime requires explicit Gemini model and API key; normalized sentence-transformer ranking. No public exposure, no production merge. Browser interaction, real provider compatibility, dependency pinning, rate limits and deployment pending. CI pending.

PKI-007 validation: run 48313970648 at a0b3f26 succeeded; 25 tests passed in 0.191s. Actual loopback HTTP GET /, POST /documents and POST /ask returned 200. Providers simulated; browser JavaScript and real Gemini/embedding acceptance pending.

## PKI-008
Native extraction (f35bfa1), authorized upload API (cbe8dd3), UI upload (bd2af73), four extraction tests (b88f3a0), CI dependencies (fb75310), upload integration test (c3780d4), pilot guide update (314066a). Trusted local files only, 180000-byte raw limit; no OCR, DOCX tables or hostile-file sandbox. Dependencies not pinned yet. CI pending. No merge/deploy.

PKI-008 validation: run 48315365714 completed successfully; 30 tests passed in 1.111s. Parser versions verified in installation logs.

## PKI-009
Single-process authenticated per-actor fixed-window limiter (1c55c58, 0418013), default 30 requests/60s, capacity 10000 actors. Tests (30e2622,c9882a5). Pinned observed CI document dependencies (8376aeb,7562010). No distributed or unauthenticated rate limiting; production gateway still required. Real provider dependencies and browser acceptance pending. CI pending. No merge/deploy.

Browser acceptance script (c499b29) and Chromium CI (304d157) added: upload, memory, query, citation and unauthorized project denial with simulated providers. Browser CI evidence pending.

PKI-009 validation: run 48316717627 at f9d6b9c succeeded; 33 tests passed in 1.108s, including HTTP 429, actor isolation/reset and capacity. Browser workflow added afterward and not yet validated.

## PKI-010
Browser CI run 48316851480 at 6214e77 succeeded: 33 tests and Browser acceptance passed; Playwright 1.65.3 installed. Legacy metadata keys arquivo/chunk verified statically. Added synthetic real-provider runner (4a65e4e) and opt-in workflow (c5c2dc9). Workflow dispatch requires workflow on default branch; do not merge just to run it. Local runner is available on feature branch. Real Gemini credential/model unavailable to current connector; no secret access, no real-provider result. Threshold .5 experimental; one synthetic scenario is not comprehensive calibration. No merge/deploy.

## PKI-011
PKI-010 push CI run 48317205241 succeeded. Added interactive hidden-key/model selection entrypoint (ddddbf5) and isolated Windows launcher. Local launcher requires Python 3.11, network, valid Gemini credential; not executed on Windows by current connector. Use separate checkout outside legacy project. No real provider result, no merge/deploy.

## PKI-012
User Windows output confirms clone, Python 3.12 environment and dependency installation after using Windows CA bundle. 33 tests ran, one cleanup error WinError 267 on access.db. Static inspection identified test_audit_denial using sqlite3 connection context without closing; corrected explicit closing. Windows rerun pending. Real provider acceptance not reached. No merge/deploy.

PKI-012 Windows validation: user terminal screenshot confirms 33 tests passed in 0.964s, HTTP roundtrip returned 200. SQLite cleanup fix validated locally. Interactive Gemini credential prompt reached, then interrupted by Ctrl+C. Real-provider acceptance remains pending; no merge/deploy.

## PKI-013
Removed speculative credential regex; integrated protected graphical prompt and sanitized SDK listing errors (6ec9ca3). Fixed whitespace project alias isolation across governance/auth/memory/store (ab84ba6,313ddda,64bd77b,28a40b6); added regression (ffa62c0). Existing noncanonical pilot identifiers must not be used; no migration of existing data performed. CI and real provider acceptance pending. Prior 33 Windows tests remain historical evidence. No merge/deploy.

## PKI-014
Windows screenshots confirm SDK model listing, selection gemini-2.5-flash, embedding download/load and semantic ranking assertion passed (execution reached generation). Gemini generation failed; original exception suppressed by adapter. Added sanitized error classification and progress messages. Generation and abstention remain unvalidated; no merge/deploy.

## PKI-015 — Real provider acceptance
2026-12-09: operator screenshot confirms Windows Python 3.12 acceptance script returned status passed with gemini-3.6-flash, real embedding model, semantic ranking, answer/citation and abstention checks. Relevant scores approximately 0.7482 and 0.2394; unrelated 0.1810 and 0.1564; threshold 0.5. Previous gemini-2.5-flash returned HTTP 404. Evidence is a single controlled scenario, not broad quality or production validation. No merge or public deployment performed.

## PKI-016 — Pilot release candidate
CI run 48328555139, job 148390309721, on d80449c: 34 tests passed in 1.145s; Chromium browser acceptance passed. Real provider acceptance separately recorded in PKI-015. Local pilot documentation updated to reflect evidence. Public deployment remains blocked by loopback-only WSGI runtime and absence of a validated production hosting/security configuration. No merge or deployment performed.

## PKI-017
Deployment architecture documented in docs/DEPLOYMENT.md (83ae081). Existing runtime and API reviewed; loopback server preserved. Private persistent single-instance staging selected as design, not provisioned. Hosting provider, resource sizing, production server implementation, TLS/access gateway and deployment acceptance remain pending. No cost incurred, no merge/deploy.

## PKI-018
Created separate staging factory (f29c109), loopback Gunicorn configuration (8d22cb4), candidate requirements (86b2f44), three configuration rejection tests (be24998). Local runtime untouched. CI pending; Gunicorn startup and target dependency resolution not yet tested. No hosting provisioned, no merge/deploy.

## PKI-019
Added Linux Gunicorn subprocess HTTP and restart persistence smoke test (870cfe4), integrated into CI (296211e). Synthetic providers only; actual staging factory with real providers, dependency lock, gateway and hosting acceptance remain pending. CI results not yet verified. No merge or deployment.

## PKI-020
CI 48330622148 job 148397813667 passed 37 tests in 1.099s, Chromium, Gunicorn 27.0.1 HTTP and restart persistence smoke. Gunicorn pinned to observed version. Added illustrative Caddy mTLS gateway config preserving application Bearer authorization; not validated or provisioned. Remaining: target dependency resolution, host sizing/provisioning, gateway validation, backups and real remote acceptance. No merge/deploy.

## PKI-021
Hosting candidate: OCI Always Free VM.Standard.A1.Flex, up to 2 OCPUs/12 GB RAM and shared 200 GB block storage per current official documentation https://docs.oracle.com/pt-br/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm . Google e2-micro 1 GB RAM is less suitable. OCI capacity, existing tenancy quota, idle reclamation and ARM64 dependency compatibility remain unverified. Proposed initial VM 2 OCPUs/12 GB, 50 GB boot volume, Ubuntu ARM64, no paid upgrade; only if remaining free quota permits. Operator console access required; no VM provisioned. Keep SSH restricted, no public application port. No merge/deploy.

## PKI-022 — Hosting reassessment
Operator reports no OCI access. Remove OCI from critical path. Official Hugging Face Spaces documentation https://huggingface.co/docs/hub/spaces-overview and https://huggingface.co/docs/hub/main/spaces-storage confirms new Docker compute Spaces require paid plan and default disk is ephemeral. Reject as zero-cost deployment of existing WSGI architecture. Preserve validated local pilot; consider controlled local demonstrations and public product documentation independently of hosted SaaS. No remote host selected, no merge/deploy, no cost incurred.

## PKI-023
Prepared v0.1.0-rc.1 release notes (d582632) and README section (c2e4f18). Original academic attribution retained. No tag or release created; connector lacks release/tag creation. Main unchanged. Public SaaS deployment remains blocked; local pilot distribution is separate.

## PKI-024
Prime-Performance feature/pki-portfolio branched from main 676ddd3. Bilingual portfolio card added in src/App.tsx commit 6aff46a; CTA uses existing contact section and links release notes. No production changes. Build, preview and deployment acceptance pending.

## PKI-025
Prime Performance PR29 head 6aff46a: website build 48334310021 and advisor tests 48334310062 succeeded. Added branch-specific bilingual prerender assertions and advisor-enabled build to CI; results pending. Preview/live verification and merge/deploy pending. No production changes.

## PKI-026
PR29 head 718ab67: CI 48347343906 passed bilingual prerender assertions and advisor-enabled build; advisor tests 48347343769 passed. Squash merged to Prime-Performance main bc8f668ee891093f5e6c791f1bc13f028c89da02. Cloudflare preview/live deployment and visual verification remain pending; operator local authenticated Wrangler required. PKI application PR remains draft; no hosted SaaS.

## PKI-027 / PKI-028
Operator terminal screenshots confirm successful preview deployment 6975918a.prime-performance-4tb.pages.dev and main deployment 9b0ca92a.prime-performance-4tb.pages.dev using Wrangler 4.172.0. Worker compiled and Functions uploaded. Custom domain PT/EN could not be retrieved by assistant web tool; live visual acceptance remains pending. No PKI SaaS deployment. No release tag created.

## PKI-029
Latest prior head 4d4fe95 CI 48353257500 succeeded. PR4 title/body updated to private pilot v0.1.0-rc.1; remains draft because original merge gates include remote deployment and legacy runtime regression, not evidenced. Release candidate may be tagged on feature branch without merging. Connector lacks create-tag/release action. Operator must create GitHub prerelease explicitly targeting feature branch. Official site PT/EN retrieval failed again; visual confirmation pending. No repeat deployment.

## PKI-030
Tag v0.1.0-rc.1 resolved via GitHub commit lookup to 1eec099402e4020ffae56460184285141df4405f, matching feature branch at release time, not main 15a4421. Operator confirmed release listing is correct. Release metadata not independently retrieved. Tag remains immutable; this checkpoint is post-release documentation. Official website visual acceptance not separately confirmed. Remote hosting deferred; PR4 remains draft.

## PKI-031
Prepared commercial pilot scope, proposed pricing hypothesis, synthetic demo and acceptance criteria in docs/PKI_COMMERCIAL_PILOT.md. LinkedIn announcement drafted, not posted. No client, sale or market validation claimed. No runtime changes or release tag movement.

## PKI-032 — Consolidation and handoff
Operator elected to archive this conversation and centralize continuity in PKI-Evolução. Reconcile actual repository state and any subsequent work in that conversation before making changes. Preserve validated local MVP, 37-test evidence, real Gemini acceptance, release tag v0.1.0-rc.1 (1eec099), and previously deployed bilingual Prime Performance portfolio. Commercial pilot proposal and PT/EN LinkedIn drafts exist; actual LinkedIn publication and definitive visual identity were not independently confirmed in this conversation. Check existing assets and publication evidence before creating replacements. Remote hosting and production acceptance were deferred; PR4 was draft at last recorded inspection. Do not repeat validated tests or deploy unless changes or concrete evidence require it. No new implementation, tag movement or deployment performed by this handoff.
