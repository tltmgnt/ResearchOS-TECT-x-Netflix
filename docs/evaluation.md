# Evaluation and observability (v0.6)

POST /api/evaluations (admin or researcher) accepts:
    {"cases":[{"question":"findability","relevant_ids":[1,2]},{"question":"zzzz-no-match","relevant_ids":[]}]}

IDs must exist in the current workspace. Up to 50 cases, 100 relevant IDs per case and the existing request-size limit. Both retrieval modes use the same corpus snapshot. No external models are invoked. Results are stored with per-case rankings and aggregate metrics; all workspace readers can view them.

Positive cases: precision@5 = relevant retrieved / 5 (fixed denominator), recall@5 = relevant retrieved / labeled relevant, reciprocal rank = 1 / rank of first relevant hit or zero. Macro-average across positive cases gives precision, recall and MRR@5. Empty label sets evaluate no-match accuracy separately. Metrics with no applicable cases are null, not zero. Labels are supplied by the caller and may be incomplete. These are retrieval metrics, not model faithfulness, causal inference, or business KPIs. Evaluation does not freeze the full corpus for future reproducibility.

GET /api/metrics (admin only) returns process uptime, total completed response counts and grouped request counts, mean and max handling latency by method, fixed route and HTTP status class. Evidence ID paths are normalized, other paths collapsed. No request payloads, user identifiers or authorization headers are collected. The current metrics request is not included in its own snapshot. Metrics reset on restart, are not persisted, do not include network transfer time, and do not substitute for production tracing or SLO monitoring.

Pilot gates: agree on held-out labels, independent adjudication, baseline metrics, no-match tolerance and latency/error budgets before a controlled evaluation. Synthetic examples are not Netflix results.

## v1.5 extension

New evaluation records (evaluation_version 1.1) compare lexical, concept and hybrid rankings over the same snapshot. Old records retain their two original modes; hybrid metrics are unavailable for them. Existing metric definitions and no-match behavior are unchanged.
