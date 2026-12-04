# Architecture

Browser (static HTML/JS) → authenticated JSON API → SQLite evidence, records, audit.
Search uses lexical token overlap with title weighting and a five-document limit. Briefs store stable evidence IDs and verbatim excerpts; optional external synthesis uses only approved evidence and is marked unverified. Experiments log descriptive values and sample sizes, not statistical significance. Decisions record human-supplied status and rationale; no workflow triggers external actions.

## API payload examples

- /api/evidence: {"title":"Fictional interview","source":"synthetic://1","body":"Discovery needs clearer filters.","shareable":false}
- /api/search: {"question":"discovery"}
- /api/briefs: {"question":"discovery","external":false}
- /api/experiments: {"name":"Fictional test","metric":"rate (fraction)","control":0.31,"treatment":0.34,"control_n":100,"treatment_n":100,"evidence_ids":[1]}
- /api/decisions: {"title":"Extend research","reviewer":"Demo reviewer","rationale":"Insufficient evidence for rollout","status":"proposed","evidence_ids":[1]}

IDs must exist in the current database. Responses are JSON. State returns the most recent 100 records per category; search reads the full evidence table. POST mutations and audit events are transactional. There is no delete or edit API in the MVP.

## Integration boundaries

Potential adapters for research repositories, experimentation platforms and product telemetry are conceptual only. No Netflix API is assumed. Before integrating, require approved API contracts, scoped service identities, privacy review, schema mappings, provenance and retention policies, and a sandbox environment. Do not scrape or bypass access controls.

## Executive overview (v0.2)

GET /api/overview computes counts across all local records and status counts across decisions, plus the latest ten records. GET /api/evidence/{id} retrieves the stored source text by positive ID. Both require bearer authorization. The UI can export the overview as JSON; the export is not a complete backup or independently verified executive report. Search removes a small English stop-word set and remains lexical, not semantic. Synthetic fixtures test known retrieval behavior.

## v0.3 knowledge layer

The optional `retrieval_mode: concept` on search and briefs uses local controlled-vocabulary expansion. The default lexical mode remains backward compatible. GET /api/graph derives an adjacency graph from persisted records and evidence; references are explicit while topic associations are inferred. No separate graph database or embedding service is required. See [knowledge model](knowledge.md).

## v0.4 orchestration

The orchestration.py module composes retrieval, extractive synthesis, rules-based critique and review planning. Workflow records and review records are immutable via the API. A new additive workflow_reviews table links one review per workflow. BEGIN IMMEDIATE serializes review transitions. Existing databases are upgraded by init. Graph review edges connect recent review and workflow nodes when both are in scope. No workflow executes operational actions or writes a decision automatically.

## v0.5 access and adapter layer

identity.py validates configured named principals and enforces method/route and selected payload permissions before dispatch. Context-local actor attribution is added to mutation audit events. adapters.py imports bounded JSON batches using an additive imported_evidence table and a unique source-system/external-ID key. Conflicting content rolls back the entire transaction. Existing databases are upgraded in init. See [identity and adapters](identity.md).

## v0.6 quality and observability

evaluation.py compares both retrieval modes on caller labels within a database transaction, saving results as an evaluation record. observability.py collects fixed-route/status-class process-local aggregates with a lock. The metrics endpoint is admin-only; unknown paths are collapsed and evidence IDs normalized. No payload content or principal identifiers are included. See [evaluation](evaluation.md).

## v0.7 operations

runtime.py limits concurrent connection handlers using a semaphore, applies socket inactivity timeouts and drains active handlers on normal shutdown. operations.py uses SQLite's backup API and verifies database integrity, schema and foreign keys before publishing a private snapshot to a new path. /ready checks read-only database accessibility and expected schema. Docker health checks use readiness. See [operations runbook](operations.md).

## v0.8 interoperability

exchange.py defines a versioned offline JSON envelope and canonical SHA-256 checksum. The exporter reads explicitly selected evidence in a transaction and audits its checksum. The importer validates the envelope and checksum before delegating to the existing atomic import adapter. No shareability flags, credentials, decisions or audit history are transferred. API capability discovery reports the supported version and exchange permissions. The origin namespace is operator-assigned and must be unique across source workspaces; checksums do not authenticate origin. See [exchange contract](exchange.md).

## v0.9 acceptance framework

pilot.py registers immutable plan records and validates assessment records against a later evaluation, checklist attestations and evidence IDs. Separate configured principals are required for plan and assessment. A transaction serializes the one-assessment-per-plan rule. Failed gates prohibit recommend_sandbox; revise/reject remain available. Counts and records appear in the executive dashboard. No external actions or deployment authorization occur.

## v1.0 integrated validation

validate_release.py exercises actual local HTTP services backed by temporary SQLite databases and random role credentials. It validates the complete fictional workflow, two-workspace exchange, administrator-only metrics and recovery into a fresh database. The CI workflow runs it alongside regression tests, JavaScript syntax checking and container smoke tests. The release is a local reference implementation; production approvals remain separate.

## v1.1 integration transport

The connector role has a separate deny-by-default GET policy and only two ingestion POST routes. Its configured principal name is the permitted source namespace. The standalone connector_client.py makes an operator-authorized push to a selected ResearchOS origin after capability negotiation. It is not a server-side remote fetcher or an automated sync service. See [connector guide](connectors.md).

## v1.2 grounded drafting

grounding.py implements bounded local extraction and an optional structured model call. Exact quote and reference validation precede persistence; abstention is allowed. A separate reviewer assesses every claim once under a serialized transaction. New records and counters use the existing schema and audit infrastructure. The legacy free-text brief mode is unchanged and does not gain claim validation.

## v1.3 evidence lifecycle

lifecycle.py migrates additive evidence columns, validates complete policy updates and emits lifecycle_event records in the same transaction. Retrieval omits archived sources; external retrieval and explicit exchange export reject archived, restricted and held sources. Direct inspection and existing records remain available for traceability. Retention dates populate an administrator review queue, not a deletion scheduler. Backup verification checks the new schema. See lifecycle.md.

## v1.4 workspace isolation

workspaces.py validates a bounded deployment registry, unique credential ownership and non-aliased database paths. Each database is initialized and marked with its workspace name. Authenticated requests select their database from credential matching, never from a request-supplied workspace ID. Roles and process-local metrics are scoped to that workspace. Public readiness reports aggregate health only. Explicit evidence exchange can transfer selected authorized records between workspaces; no shared search index or automatic federation exists.

## v1.5 hybrid ranking

ranking.py computes BM25 over the eligible active evidence rows of the selected workspace, weighting title tokens twice and adding a fixed controlled-vocabulary concept boost. The hybrid ranker is deterministic and exposes component scores and matching terms. No persisted index or embeddings. Evaluation v1.1 compares all three modes. Legacy evaluation records remain readable and cannot satisfy a hybrid pilot without a hybrid result.

## v1.6 experimentation

experimentation.py registers immutable API ab_plan records, validates final aggregate counts against the registered horizon, and saves one ab_analysis per plan inside a write transaction. It conditionally computes binary outcome statistics and records separate significance and practical threshold indicators. Overview counters and graph links expose plans and analyses. No user-level data collection, assignment, rollout or external model call is implemented.

## v1.7 strategy portfolio

strategy.py uses existing workspace records for strategic_objective, kpi_observation, strategic_initiative and initiative_review. Date-key uniqueness for observations and one review per initiative are serialized with write transactions. Portfolio projection chooses the latest measurement date, ranks subjective rubric scores and bounds returned lists to 100 each. Existing graph edges expose objective and related-record associations. No cross-workspace aggregation, automatic approval or external calls.

## v1.8 retrieval infrastructure

search_index.py stores token frequencies, legacy title/body weights, concept postings and document lengths in workspace-local SQLite tables. Query matching uses indexed term lookups with current eligibility joins; hybrid corpus totals use eligible document metadata. Only the top five original source bodies are fetched. Evidence insertion and index updates share a transaction. Migration backfills existing data, and an administrator can rebuild the derived index. The scan ranker remains a parity oracle. Overview uses SQL aggregation rather than decoding all records. See performance.md.

## v1.9 security controls

security_controls.py validates JSON and request framing and maintains a bounded process-local token bucket per configured workspace/principal. model_gateway.py is the shared external completion transport for free-text and structured drafts; it uses a fixed HTTPS origin, certificate validation, no redirects/proxies and bounded reads. Claim-level validation remains separate. See security-acceptance.md for threat model and limitations.

## v2.0 candidate integration

The existing runtime, workspace schemas and security boundaries are retained. validate_release.py now uses real loopback HTTP calls including a namespace-scoped connector into a second database on the same server, a provider guard, grounded claims, registered binary analysis, KPI portfolio and lifecycle policy. The verified snapshot is restored into a fresh path and inspected for persisted portfolio, index and policy. CI stores synthetic JSON reports for traceability; see release.md.

## v2.1 optional federation

federation.py validates explicitly selected OAuth access tokens by configured HTTPS introspection, then resolves exact subject mappings to existing workspace and principal objects. Route allowlists intersect with role permissions; provider roles are ignored. Local credentials are never sent when recognized. Per-principal budgets include mapped subjects; separate bounded provider attempts and concurrency protect the optional transport. Browser authorization-code flow and enterprise SSO are not implemented.

## v2.2 protected backup boundary

protected_backup.py is a separate optional POSIX host tool, not part of the HTTP runtime. It uses the existing verified SQLite snapshot operation, then encrypts the entire snapshot with AES-256-GCM. Restore authenticates the envelope before writing and verifies SQLite before publication. The live database, postings and original evidence are still plaintext at application level. Use encrypted volumes and protected staging for any authorized data. See protected-backup.md.

## v2.3 audit linkage

audit_chain.py links the existing audit event fields with SHA-256 and previous digest, using a random chain identity and persisted head/count. Writes share the event transaction. Migration baselines old rows once; startup and backup verification inspect the full chain. Trusted external checkpoints can be compared to a current prefix without sending event bodies. No external service or signature is configured.

## v2.4 Kubernetes sandbox

The Kustomize base under deploy/kubernetes packages the existing image in a single-replica Recreate deployment with persistent SQLite storage, a non-root restricted pod and a ClusterIP service. Both optional external providers are disabled. NetworkPolicy requests deny-all ingress/egress; enforcement depends on the CNI. The runtime remains single-writer and does not implement distributed storage or HA. See kubernetes.md.
