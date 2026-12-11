# Security model

The governed service requires an actor supplied by a trusted authentication layer. Never accept an actor identifier from an unverified request body. Bootstrap is administrative only. Raw storage and service methods must not be exposed as public endpoints.

Reader: ask. Editor: ask, document and memory writes. Owner: editor permissions plus membership grant/revoke. Self membership changes are denied. Audit records authorization decisions, not operation completion, and excludes question/document contents. SQLite audit is not tamper-proof. Protect database files with OS permissions and backups. Revocation applies to subsequent authorization checks; in-flight operations may finish. Project membership does not replace authentication, encryption or tenant infrastructure isolation.

Do not deploy publicly until authentication, endpoint enforcement, provider data handling, secret management, limits and runtime acceptance are verified. No confidential data in the public repository.
