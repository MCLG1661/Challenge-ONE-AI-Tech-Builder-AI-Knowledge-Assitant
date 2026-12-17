# Security model

The governed service requires an actor supplied by a trusted authentication layer. Never accept an actor identifier from an unverified request body. Bootstrap is administrative only. Raw storage and service methods must not be exposed as public endpoints.

Reader: ask. Editor: ask, document and memory writes. Owner: editor permissions plus membership grant/revoke. Self membership changes are denied. Audit records authorization decisions, not operation completion, and excludes question/document contents. SQLite audit is not tamper-proof. Protect database files with OS permissions and backups. Revocation applies to subsequent authorization checks; in-flight operations may finish. Project membership does not replace authentication, encryption or tenant infrastructure isolation.

Do not deploy publicly until authentication, endpoint enforcement, provider data handling, secret management, limits and runtime acceptance are verified. No confidential data in the public repository.

## PKI-GOV-04 / PKI-032–035 — private single-company pilot

Use a dedicated data directory and OS identity per company. Keep the CLI
accessible only to trusted operators with database access. The owner argument
is an asserted administrative identity, not authentication. Never expose this CLI
over HTTP. Use Python 3.11+ and SQLite with JSON support.

Before upgrading, stop all processes and back up the complete directory.
Restart only with the new version after verifying the backup. Governance creates
an additive permissions table. Old readers and editors now require explicit
read grants even for prior content. Owners retain project-wide local read.
Project write roles are unchanged. A newer document ID needs new grants.
Do not recycle IDs or replace individual databases. Restore all four together.

For an existing member, replace the example values with approved IDs returned
by ingestion. Use the same commands with deny to withdraw. Grant questions
only after reviewing the provider terms, the user's intended input and the
project's data policy. All free text from that member's queries may be sent.
Export approves one resource for any authorized reader in that project.
Even owners need question and export approvals for Gemini.

    python -m prime_knowledge.runtime --data DATA policy A owner allow read --member r --kind document --resource 1
    python -m prime_knowledge.runtime --data DATA policy A owner allow questions --member r
    python -m prime_knowledge.runtime --data DATA policy A owner allow export --kind document --resource 1

Use --kind memory for memory IDs. No eligible evidence produces insufficient.
Missing question approval produces 403. Review and regrant after member removal.
Current Gemini adapter marks itself external. Custom generators are trusted
local code unless marked external=True. Never wrap an external provider in an
unmarked callable. Direct provider acceptance scripts are for synthetic data only.
Rechecks cannot retract an already dispatched request. No automatic PII redaction.

### Offline recovery

Stop all writers. Use private parent directories, a restrictive umask (077 on
POSIX) and encrypted storage. The backup contains authentication data. In Python:

    from prime_knowledge.recovery import backup, restore
    digest = backup("DATA", "backup-01")
    # Save this digest independently in a trusted record.
    restore("backup-01", "recovered-01", digest)

Use fresh destinations. This covers the four SQLite files only. Protect secrets
and deployment configuration separately. Verify counts, permissions, revocations
and token validity before switching. Revoke stale grants and tokens. A digest
stored alongside a writable backup cannot establish authenticity. For rollback,
keep the service offline and use the pre-upgrade snapshot with the previous
binary in isolation. Old software does not enforce the new policy.

## PKI-GOV-05 — controlled policy queries (PKI-036 through PKI-040)

Back up the four databases offline before rollout. Use a synthetic project
first. Trusted operators only, with an existing project and authorized owner.
The CLI asserts the owner's identity and must stay behind OS access control.

    python -m prime_knowledge.runtime --data DATA lifecycle A owner control
    python -m prime_knowledge.runtime --data DATA lifecycle A owner approve --doc 1
    python -m prime_knowledge.runtime --data DATA sensitive A owner "contract exception"
    python -m prime_knowledge.runtime --data DATA pending A owner
    python -m prime_knowledge.runtime --data DATA review A owner TRACE rejected
    python -m prime_knowledge.runtime --data DATA lifecycle A owner revoke --doc 1

Control is opt-in and one-way. Existing projects retain latest-version retrieval
until activation. Activation excludes all unapproved versions and operational
memory. Grant read and export separately. Use immutable version IDs from upload.
Approval supports --starts and --ends in UTC Unix seconds, inclusive start and
exclusive end. A draft or future version leaves the current version available.
Once effective, a higher version of the same exact filename supersedes earlier
versions even after expiry or revocation. Approvals are single use. Revoked
versions cannot be reapproved. No automatic deletion or retention schedule.
Do not downgrade against controlled data. Older code ignores these controls.

Controlled answers require claims with 1-based citations. Output claim sources
index the returned sources starting at 1. The service rejects unsupported
formats and invalid indices. Reviewers must verify meaning and completeness.
The conflict flag relies on model detection. Case-insensitive substring rules
apply before retrieval in all configured projects. They require local curation
and cannot identify every sensitive query. Review referrals return no answer.

The operations table in access.db records trace, actor, project, timestamps,
outcome, reason, cited resource IDs, chunk numbers and claim mappings. Document
IDs identify exact versions in docs.db. Started without a finish needs investigation.
Authorization denials also appear in audit. No raw question or response is stored
in operations. Route the original request separately via an approved private
channel using the trace ID. A different project owner records approved, rejected
or corrected once. Arrange a second owner before enabling referrals. Decisions
record an offline human disposition only. They never bypass access checks or
automatically release a response. Protect both databases and their logs.
