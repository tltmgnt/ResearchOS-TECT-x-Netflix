# CPTO-oriented pilot proposal

This is an independent proposal, not a statement of Netflix strategy or approval.

## Hypothesis
A complementary evidence layer could reduce time spent locating and synthesizing research while preserving provenance and human decision authority.

## Stages
1. Discovery: agree on a bounded workflow, stakeholders, permitted data and baseline.
2. Sandbox: synthetic corpus, evaluate retrieval relevance, source coverage and unsupported claims.
3. Controlled pilot: only after authorization, compare time-to-evidence, citation accuracy, research reuse and reviewer satisfaction against the current process.
4. Review: assess privacy, security, cost, operational fit and decision quality; explicit human go/no-go.
5. Production: separate implementation and operational approval after the security gates in SECURITY.md.

Proposed measures (targets to be agreed, not claims): median time to retrieve evidence; precision of cited evidence; rate of unsupported model claims; percentage of decisions with traceable evidence; manual review effort; incident rate. No rollout or experiment inference should be made from synthetic data.

Potential stakeholders: Product & Technology, Consumer Research, Data & Insights, Experimentation, Security, Privacy and Legal. No participation is confirmed.

## v0.9 executable sandbox acceptance protocol

1. Admin/researcher registers a plan using POST /api/pilot-plans: title, scope, mode (lexical/concept), minimum_cases (2–50), and thresholds for precision_at_5, recall_at_5 and no_match_accuracy (0–1). Agree criteria with stakeholders before testing; no universal thresholds are prescribed.
2. Run a later labeled evaluation with both relevant and no-match cases. A missing metric fails its gate. The plan's record ID must precede the evaluation record ID; this does not prove labels or data were held out.
3. A different configured admin/reviewer principal submits POST /api/pilot-assessments with plan_id, evaluation_id, checks (authorized_data, security_review, recovery_drill, source_review; booleans), outcome (recommend_sandbox, revise, reject), rationale, evidence_ids, baseline_minutes, observed_minutes and measurement_method. Each plan allows one assessment; register a new plan for revisions.
4. A continuation recommendation requires every numeric and attestation gate to pass. The time comparison reports only supplied positive task durations and their relative difference. Use matched tasks and document sampling, conditions, and uncertainty; no causal benefit or financial ROI is established.
5. Present the packet to authorized stakeholders for separate approval. Never interpret sandbox acceptance as an official Netflix or CPTO endorsement or production authorization.

Suggested synthetic demonstration: create named researcher and reviewer tokens, load demo data with admin, register a concept-mode plan with two cases and thresholds 0.4 precision, 0.8 recall, 1.0 no-match accuracy, run the findability and zzzz-no-match labeled cases, then review using fictional attestations and timings. These values demonstrate mechanics only. Actual pilot thresholds, security sign-off, data access and business outcomes are unknown.

With v1.5, a pilot may also register hybrid as its retrieval mode. A later evaluation must actually contain that mode; an older two-mode evaluation cannot satisfy a hybrid plan.
