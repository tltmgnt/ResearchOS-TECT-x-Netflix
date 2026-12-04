# ResearchOS-TECT × Netflix

Independent, proposed strategic integration framework for AI-native research intelligence, institutional knowledge, experimentation, product innovation, and evidence-driven executive decision-making, aligned with CPTO leadership domain.

**Not affiliated with, endorsed by, or integrated with Netflix.** No Netflix credentials, internal systems, proprietary datasets or executive approval are implied. All demo records are fictional.

## Run locally

Requires Python 3.11+; the runtime has no third-party dependencies. The optional host-only encrypted backup CLI and full regression suite require `python -m pip install -r requirements-backup.txt`.

```sh
git clone https://github.com/tltmgnt/ResearchOS-TECT-x-Netflix.git
cd ResearchOS-TECT-x-Netflix
export RESEARCHOS_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
echo "$RESEARCHOS_TOKEN"
python app.py
```

Open http://127.0.0.1:8080 and paste the token. Use **Load fictional demo**, then search for "discovery", create a brief, log an experiment, and record a decision referencing evidence IDs. Data persists in SQLite. Set RESEARCHOS_DB to change the database path.

```sh
python -m unittest discover -s tests -v
```

Docker (local development only):
```sh
docker compose up --build
```
Set RESEARCHOS_TOKEN in your shell first. The container is exposed only on host loopback.

## v2.4 — Kubernetes sandbox deployment

A Kustomize manifest set defines a restricted, single-replica, persistent SQLite sandbox with a ClusterIP service, explicit secret provisioning, resource limits, startup/readiness/liveness probes and default-deny network policy. CI includes a disposable kind deployment and restart/persistence smoke test. No cloud resources are provisioned by this repository, no image is published and no production exposure is supported. See [Kubernetes deployment guide](docs/kubernetes.md).

## v2.3 — tamper-evident audit linkage

Application audit events now have transactionally linked SHA-256 digests and workspace-chain checkpoints. Existing events are baselined at migration; backup verification checks the chain. Administrators can inspect local integrity and operators can verify a separately retained historical checkpoint using `audit_chain.py`. This detects inconsistencies but does not prevent a privileged writer from rewriting unanchored history. See [audit integrity and governance](docs/audit-integrity.md).

## v2.2 — authenticated encrypted backups

Optional POSIX host CLI creates verified SQLite snapshots protected with AES-256-GCM, random keys and nonces, authenticated envelope metadata, owner-only files, no-overwrite restore and explicit re-encryption under a new key. Live SQLite files and search indexes are not encrypted by this application. Use separately protected keys and encrypted private staging. See [protected backup guide](docs/protected-backup.md). The app container remains dependency-free; run the CLI on an authorized host with the optional dependency.

## v2.1 — optional federated access-token validation

An opt-in OAuth introspection adapter validates access tokens against one configured HTTPS identity provider and maps an exact subject to a local workspace, non-admin role and explicit route allowlist. Provider role/group claims do not grant privileges. Static local access remains available. This is an API-side federation integration point, not browser OIDC login, SSO or live provider certification. See [federation guide](docs/federation.md).

## v2.0 — integrated reference platform candidate

The integrated synthetic validation now exercises all major feature families: scoped identity, indexed retrieval, evidence grounding, human review, experimentation, executive portfolio, pilot acceptance, namespace-scoped connector exchange, lifecycle controls, metrics and recovery. CI preserves synthetic validation and benchmark reports. Review the exact commit's CI result before declaring the candidate verified. See [candidate release governance](docs/release.md), [executive brief](docs/executive-brief.md) and [engagement package](docs/engagement.md). This is not an enterprise-certified or deployed platform.

## v1.9 — security hardening and acceptance gates

Strict UTF-8 JSON parsing rejects duplicate members, invalid Unicode, nonfinite values and excessive nesting. HTTP framing rejects duplicate critical headers and unsupported encodings. Authenticated principals have workspace-scoped request budgets. Both optional model paths share fixed-endpoint, certificate-validated bounded transport without redirects or environment proxies. Adversarial regression tests and a threat model document remaining risks. See [security acceptance](docs/security-acceptance.md). No production certification is claimed.

## v1.8 — indexed retrieval and performance tooling

Workspace-local transactional postings replace repeated full-text scans while preserving lexical, concept and hybrid ranking semantics. The index is backfilled on migration and updated atomically with evidence creation. Administrators can inspect or rebuild it. Overview counts use SQL aggregation. Run `python benchmark_search.py` for isolated synthetic parity and timing measurements. See [performance guide](docs/performance.md). No production throughput or latency guarantee is claimed.

## v1.7 — executive strategy portfolio

Register evidence-linked objectives and KPI targets, dated observations, and proposed research initiatives with transparent weighted ratings. A separate named reviewer records research prioritization, deferral or rejection. The workspace-scoped portfolio shows current target progress and ranked initiatives; it does not authorize allocation or product rollout. See [strategy portfolio](docs/strategy.md).

## v1.6 — fixed-horizon binary experimentation

Register a hypothesis, direction, metric, sample sizes, alpha and minimum practical effect before recording a single final analysis. The offline engine reports absolute and relative differences, a conditional Newcombe confidence interval and a pooled two-sided proportion z test when design attestations and expected counts permit. It separates statistical signals from practical effect thresholds; no rollout decision is made. See [experiment methodology](docs/experimentation.md). Existing descriptive experiment records are unchanged.

## v1.5 — hybrid research retrieval

A third offline ranking mode combines Unicode-normalized BM25 lexical relevance with a transparent controlled-vocabulary boost. Search and workflow packets expose score components, matching terms and eligible corpus size. Evaluations compare all three modes; existing evaluation records remain readable. No embeddings, external retrieval provider or global workspace index are used. See [hybrid ranking](docs/ranking.md).

## v1.4 — isolated local workspaces

Configure up to 16 separate SQLite workspaces on one local server. Credentials are globally unique and bound to exactly one workspace; all data routes, role checks and authenticated request metrics operate within that workspace. A database binding marker rejects accidental reassignment. Existing single-workspace configuration remains the default. Explicit authorized evidence exchange is the only implemented cross-workspace transfer mechanism. See [workspace configuration](docs/workspaces.md). This is application-level isolation, not independent infrastructure or record-level access control.

## v1.3 — knowledge lifecycle and retention review

Administrators can classify evidence as internal or restricted, archive/reactivate it, record preservation holds and assign retention review dates. Restricted, archived and held evidence is blocked from new external model transmission and exchange export; archived evidence is omitted from new retrieval. All existing records, direct inspection and backups are retained. This is a prospective policy layer, not erasure, access isolation or compliance certification. See [lifecycle governance](docs/lifecycle.md).

## v1.2 — structured evidence grounding and claim review

Generate local extractive drafts or optional administrator-authorized structured model drafts. Each claim must cite a supplied evidence ID and exact source quote. Unsupported IDs or invented quotes reject the draft. A separate named reviewer judges every claim as supported, unsupported or uncertain. See [grounding and review](docs/grounding.md). Exact quote checks are not semantic verification or a hallucination detector. External model calls remain unverified in live environments.

## v1.1 — scoped integration principals and push client

A dedicated connector principal can submit authorized evidence batches or exchange envelopes only to its configured source namespace. It cannot read workspace data, search, export, request AI, or review decisions. The operator-run `connector_client.py` negotiates API compatibility before transfer and uses verified HTTPS or literal loopback HTTP; redirects and environment proxies are disabled. See [connector integration guide](docs/connectors.md). No third-party service is connected automatically.

## v1.0 — integrated reference platform

Run `python validate_release.py` to exercise the complete fictional workflow in isolated temporary workspaces. It checks access controls, retrieval, briefs, orchestration, experiment/decision records, pilot acceptance, data exchange, metrics and verified recovery. It generates temporary credentials and never connects to a configured workspace. See [release checklist](docs/release.md), [executive brief](docs/executive-brief.md) and [changelog](CHANGELOG.md). A successful validation is a reference-platform milestone, not production certification.

## v0.9 — strategic sandbox pilot and acceptance

Register retrieval acceptance thresholds before evaluation, then use a separate named reviewer to record a gated sandbox assessment and descriptive time comparison. Missing metrics or failed checklist attestations block a continuation recommendation. See [pilot proposal and acceptance protocol](docs/pilot.md). This is not a production or Netflix approval workflow.

## v0.8 — interoperable evidence exchange

Versioned JSON bundles transfer selected evidence between authorized local workspaces. Bundles include a deterministic SHA-256 checksum, strict format/version validation, bounded batch size and idempotent import. Imported evidence remains non-shareable. See [exchange contract](docs/exchange.md) and [JSON schema](contracts/evidence-exchange-v1.schema.json). No remote connector is implemented.

## v0.7 — operational resilience and recovery

Local deployment now includes a readiness probe, bounded HTTP workers, socket inactivity timeouts, graceful termination, container health checks and a persistence smoke test. Use the SQLite-aware operations CLI for verified snapshots and non-destructive restores. See [operations runbook](docs/operations.md). These are single-node reliability controls, not high availability.

## v0.6 — evaluation and service observability

Run offline labeled retrieval comparisons across keyword and concept modes; persist precision@5, recall@5, MRR@5 and no-match accuracy. Administrator-only aggregate service metrics include request counts, response classes and mean/max handling latency. See [evaluation and observability](docs/evaluation.md). No real-world quality or business impact is established by synthetic fixtures.

## v0.5 — named principals, role permissions and import adapter

Optional named bearer identities support administrator, researcher, reviewer and viewer roles. Write audit events include the authenticated principal; pre-existing events are labeled legacy-unknown. The offline JSON batch adapter validates and deduplicates authorized evidence exports atomically. Imported data is non-shareable. See [identity and adapters](docs/identity.md). All roles can read the single workspace; this is not SSO or tenant isolation.

## v0.4 — research orchestration and human review

Run a four-role local research pipeline from the dashboard. Each run stores a versioned evidence packet with source excerpts, SHA-256 hashes, limitations and suggested review steps. A missing-evidence run is blocked. Record one human review per run; acceptance is for analysis only, not a business decision. See [orchestration](docs/orchestration.md). The roles are deterministic functions, not autonomous LLM agents.

## v0.3 — concept retrieval and knowledge graph

Select Concept expansion to match a small domain vocabulary (e.g. findability → discovery) without sending data externally. Ranking adds shared-concept counts to the lexical score, and results expose matched concepts. This is auditable rule-based semantic enrichment, not a learned embedding model. The graph explorer navigates stored evidence references and inferred topic associations. See [knowledge model](docs/knowledge.md).

## v0.2 — executive visibility and retrieval quality

The overview displays workspace-wide record counts, decision status totals and an export of the ten most recent records. Inspect original evidence by ID. Exports may contain sensitive data; keep them local and protected. Search ignores common English stop words. Fixture tests check exact retrieval and no-match behavior; they do not establish real-world retrieval quality.

## Workflow

1. Ingest a source title, provenance and text; explicit permission to transmit externally defaults to false.
2. Retrieve matching evidence with deterministic lexical ranking and stable evidence IDs.
3. Generate an extractive research brief with verbatim excerpts, or explicitly select optional model synthesis.
4. Record descriptive control/treatment experiment metrics with sample sizes and evidence links.
5. Record a proposed or approved decision with a human-supplied rationale and evidence links.
6. Review persisted records and audit events in the dashboard.

The optional model mode is disabled by default. To enable it, set RESEARCHOS_ENABLE_MODEL=1, OPENAI_API_KEY and OPENAI_MODEL (a model available to your account). Only evidence explicitly marked shareable is sent to the OpenAI Chat Completions API, along with your question; obtain permission for both before use. Model output is untrusted draft text, not verified conclusions. The evidence list is attached separately; no automated decision or execution occurs. Never use real Netflix or personal data in this demo.

## HTTP API

All API endpoints require Authorization: Bearer TOKEN except GET /health and GET /ready; static dashboard assets are public. Role permissions apply to API operations. POST requires application/json. See [API and architecture](docs/architecture.md).

| Method | Path | Purpose |
|---|---|---|
| GET | /health | Service liveness |
| GET | /ready | Database/schema readiness |
| GET | /api/state | Records and audit |
| GET | /api/me | Current authenticated principal |
| GET | /api/capabilities | Version and role-specific exchange capabilities |
| POST | /api/exchange/export | Export selected evidence bundle |
| POST | /api/exchange/import | Validate and import evidence bundle |
| GET | /api/metrics | Administrator-only process metrics |
| GET | /api/lifecycle | Administrator retention review queue |
| POST | /api/lifecycle | Record complete evidence lifecycle policy |
| POST | /api/evaluations | Persist labeled retrieval comparison |
| POST | /api/pilot-plans | Register sandbox plan and criteria |
| POST | /api/pilot-assessments | Record gated sandbox assessment |
| POST | /api/import | Atomic offline evidence batch import |
| GET | /api/overview | Workspace totals and recent records |
| GET | /api/graph | Recent knowledge graph and evidence links |
| GET | /api/workflows | Recent workflow runs and reviews |
| POST | /api/workflows | Run local research pipeline |
| POST | /api/workflow-reviews | Record human review |
| GET | /api/evidence/{id} | Original evidence content |
| POST | /api/demo | Load fictional records once |
| POST | /api/evidence | Ingest evidence |
| POST | /api/search | Retrieve evidence |
| GET | /api/search-index | Administrator index coverage |
| POST | /api/search-index | Confirm and rebuild workspace index |
| POST | /api/briefs | Persist a research brief |
| POST | /api/grounded-drafts | Generate structured evidence-linked draft |
| POST | /api/claim-reviews | Record complete human claim assessment |
| POST | /api/experiments | Persist experiment observations |
| POST | /api/ab-plans | Register fixed-horizon binary hypothesis |
| POST | /api/ab-analyses | Analyze final aggregate binary counts |
| POST | /api/strategic-objectives | Register strategic KPI objective |
| POST | /api/kpi-observations | Record dated KPI measurement |
| POST | /api/strategic-initiatives | Record evidence-linked rated initiative |
| POST | /api/initiative-reviews | Record independent research prioritization |
| GET | /api/portfolio | Workspace strategy portfolio |
| POST | /api/decisions | Persist human decision |

## Pilot scope

See [pilot plan](docs/pilot.md) and [security model](SECURITY.md). This is a local reference platform with optional separate workspace databases, not production software. Enterprise identity, fine-grained authorization, data deletion/retention, verified data connectors, validated production statistical inference, independent evaluations, offsite backup management and operational approval are future gates.
