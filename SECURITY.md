# Security and privacy

This is a local demonstration, not an enterprise deployment. Do not expose the HTTP server to the internet. Use a random bearer secret, protect the SQLite file and use only fictional or explicitly authorized data. The legacy administrator token grants full workspace access. Optional named bearer credentials enforce role-based writes; all roles can read all workspace data. Reviewer display names are self-reported, while new audit events and review/decision records separately capture the authenticated bearer principal. Audit records are application-level, not tamper-proof.

No model requests are made by default. Optional external mode requires deployment configuration, per-record shareability and per-request consent. Questions and eligible source content are transmitted to OpenAI; source permission is a human assertion, not automated policy enforcement. Prompt injection remains possible; never execute model output. No credentials should be entered in evidence or questions.

Production gates: TLS, SSO, scoped authorization and tenant isolation, encryption and key rotation, retention/deletion and access reviews, data classification and DLP, immutable audit export, request limits, backups and recovery testing, model risk evaluations, legal/privacy approval, and verified integration contracts. Report vulnerabilities privately to the repository owner; do not publish secrets or sensitive data in issues.

Overview exports contain recent research and decision payloads. Protect exports as carefully as source data. Full evidence reads and overview endpoints require the same workspace bearer token; no additional per-record permissions exist.

The authenticated graph exposes evidence titles, record labels and topic associations. Treat them as workspace data. Concept matching runs locally; it does not relax the explicit shareability and consent checks for external model requests.

The v0.4 orchestration pipeline is offline and rejects external mode. Workflow and review data require an authorized bearer token. Reviewer display names are self-reported; a recorded acceptance is not authenticated enterprise approval. Source hashes detect content differences when compared to originals but do not authenticate origin or prove truth.

Named credentials are deployment-managed secrets; rotate or revoke by updating the configuration and restarting. No SSO, MFA, credential expiration, session revocation, tenant isolation or per-record access exists. All roles can read all records including audit data. Only administrators can grant external shareability or request external briefs; imports cannot grant shareability. Do not place credential JSON in Git or shell history. Imported source strings are inert metadata and never fetched.

Evaluation records may include sensitive questions and evidence IDs, and are accessible to all workspace readers. Service metrics are administrator-only, in memory, with fixed route buckets, no raw paths for unknown routes, and no payloads, tokens or principal identifiers. The service is still intended only for local demonstration.

Backups contain the complete workspace, including evidence, research, decisions and audit. They are not encrypted by the application. Store them in a restricted directory outside Git, encrypt at rest, enforce retention, and validate recovery. The CLI refuses to overwrite existing destinations. Readiness is unauthenticated and returns only status. Worker limits and socket timeouts are not comprehensive denial-of-service protection; do not expose the reference HTTP server publicly.

Exchange bundles contain selected full evidence text and provenance metadata in plaintext. Export requires an admin or researcher role plus explicit confirmation; this is not automated DLP or proof of consent. Store and transfer only through approved secure channels. The checksum detects changes relative to a known checksum but is not a digital signature or authenticity proof. Anyone able to modify a bundle can recompute it. Imports never inherit external-model sharing permissions. No credentials or external network calls are part of exchange.

Pilot assessment requires a different configured bearer principal from the planner. This is a local separation-of-duties control, not proof of distinct real people. Checklist attestations and timing inputs are not independently validated. All pilot records remain readable to workspace readers. A sandbox recommendation does not authorize production or access to third-party data.

The integrated validation script creates and removes isolated temporary workspaces and uses generated bearer credentials, loopback HTTP and no external models. Its synthetic reviewer attestations are test inputs, not security approval. A passing CI result does not replace independent security assessment.
