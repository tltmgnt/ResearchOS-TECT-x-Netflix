# Security and privacy

This is a local demonstration, not an enterprise deployment. Do not expose the HTTP server to the internet. Use a random bearer secret, protect the SQLite file and use only fictional or explicitly authorized data. The token grants full workspace access; reviewer names are self-reported and not authenticated identities. Audit records are application-level, not tamper-proof.

No model requests are made by default. Optional external mode requires deployment configuration, per-record shareability and per-request consent. Questions and eligible source content are transmitted to OpenAI; source permission is a human assertion, not automated policy enforcement. Prompt injection remains possible; never execute model output. No credentials should be entered in evidence or questions.

Production gates: TLS, SSO, scoped authorization and tenant isolation, encryption and key rotation, retention/deletion and access reviews, data classification and DLP, immutable audit export, request limits, backups and recovery testing, model risk evaluations, legal/privacy approval, and verified integration contracts. Report vulnerabilities privately to the repository owner; do not publish secrets or sensitive data in issues.

Overview exports contain recent research and decision payloads. Protect exports as carefully as source data. Full evidence reads and overview endpoints require the same workspace bearer token; no additional per-record permissions exist.

The authenticated graph exposes evidence titles, record labels and topic associations. Treat them as workspace data. Concept matching runs locally; it does not relax the explicit shareability and consent checks for external model requests.

The v0.4 orchestration pipeline is offline and rejects external mode. Workflow and review data are protected by the existing single bearer token. Review identities are self-reported; a recorded acceptance is not authenticated enterprise approval. Source hashes detect content differences when compared to originals but do not authenticate origin or prove truth.
