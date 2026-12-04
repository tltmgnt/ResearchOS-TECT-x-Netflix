# Research orchestration v0.4

## Roles and boundaries

1. Retriever: selects up to five evidence records with lexical or concept retrieval.
2. Synthesizer: extracts source text with stable evidence IDs and SHA-256 body hashes.
3. Critic: reports missing evidence, single-source limitations and concept-only matching; never claims verification.
4. Planner: suggests source review and further research, or ingestion if no evidence is available.

These roles are local deterministic functions, not autonomous AI agents. Runs are synchronous and bounded by existing corpus retrieval. No network access, tool execution or external business decision occurs. A no-evidence packet is persisted with blocked_no_evidence; other packets await human review.

## API

POST /api/workflows: {"question":"findability","retrieval_mode":"concept"}

GET /api/workflows: latest 100 workflow packets and their review, if any.

POST /api/workflow-reviews: {"workflow_id":1,"reviewer":"Demo reviewer","outcome":"needs_revision","rationale":"Seek more evidence"}

Allowed outcomes: accepted_for_analysis, needs_revision, rejected. A blocked packet cannot be accepted. Each run has at most one review; create a new run to revise. Review and workflow IDs refer to the shared records table, not evidence IDs. All endpoints require the workspace token. Review records and audit entries are committed together. Acceptance only acknowledges a research packet, never authorizes deployment.

## Pilot evaluation

Measure source relevance, excerpt accuracy, review turnaround, missing-evidence behavior and reviewer agreement on synthetic and approved labeled data. Source hash integrity is not source authenticity. Enterprise SSO, authorization, independently evaluated AI agents and human approval policy remain future gates.
