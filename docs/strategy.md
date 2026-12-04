# Executive strategy portfolio (v1.7)

Independent reference implementation for fictional or explicitly authorized evidence. No Netflix strategy, metrics or participation are implied.

## Register an objective

Admin/researcher POST /api/strategic-objectives with title, description, metric, unit, direction (higher/lower), baseline, target, baseline_on, target_on and evidence_ids. Baseline cannot be future-dated, target date cannot precede it, and target must improve in the declared direction. Use finite values in consistent units. Example baseline 0.30 and target 0.40 for a fictional completion fraction.

## Observe a KPI

POST /api/kpi-observations with objective_id, observed_on, value, method and evidence_ids. Dates are ISO calendar days between baseline and current UTC day. One observation per objective/day; historical backfill is permitted. No API edit or deletion. Progress = (value - baseline)/(target - baseline); it can be negative or greater than 100%. Latest measurement is selected by date, not insertion order. Target_met indicates latest value met target, not necessarily by the deadline. Overdue means past target date and not currently met. No observation before deadline is labeled no_observation. These are descriptive metrics, not causal impact or forecasts.

## Score an initiative

POST /api/strategic-initiatives with objective_id, title, hypothesis, ratings, rationale, record_ids and evidence_ids. Ratings must provide integers 1–5 for alignment, impact, evidence_strength and feasibility. Fixed illustrative weights: 30, 30, 25, 15 respectively. Score = sum(weight × rating)/5, range 20–100. Related record IDs must refer to supported existing research/experiment/decision/evaluation records in the workspace. Links show declared relevance, not automatically verified support. The score is subjective and cross-objective comparison may be inappropriate.

## Review and inspect

Admin/reviewer POST /api/initiative-reviews with initiative_id, outcome (prioritize_for_research, defer, reject), rationale. Reviewer must differ from initiative creator by configured principal. One review per initiative. A new initiative is needed for revision. No product decision or budget approval is created.

GET /api/portfolio returns full counts, latest 100 objectives with their latest KPI observation and up to 100 initiatives sorted by score descending then ID ascending, including review records. Rejected/deferred initiatives remain visible in ranked results; score is not authorization. A truncation flag indicates omitted rows. All human-oriented roles can read portfolio records within their workspace; connectors cannot. Graph relationships are limited to the existing graph scope.

Proposed pilot: define the rubric with authorized stakeholders before rating; assess evidence independently, document disagreements, review competing objectives and guardrails, and verify measurements at the source. Do not infer actual business impact, resource commitments or Netflix endorsement.
