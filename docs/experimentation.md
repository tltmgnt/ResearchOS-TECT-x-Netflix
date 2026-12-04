# Fixed-horizon binary experimentation (v1.6)

The reference analysis uses supplied aggregate counts for two independent arms, one binary metric and a fixed final sample horizon. It does not allocate participants, collect events, verify randomization, calculate power, or execute rollouts. Existing /api/experiments remains descriptive.

## Plan

Admin or researcher POST /api/ab-plans with:
    {"title":"Fictional discovery test","hypothesis":"Treatment increases completion","metric":"Completion rate","unit":"Independent participant","direction":"higher","control_n":1000,"treatment_n":1000,"alpha":0.05,"minimum_effect":0.01,"evidence_ids":[1]}

Direction is higher or lower; alpha is 0.001–0.1; minimum_effect is an absolute fraction (0.01 means 1 percentage point). Counts are positive integers up to 1 billion. Register before data collection; the platform only verifies that the plan exists before analysis, not that data were unseen. Choose sample size with independent power analysis and agree on safety guardrails and multiplicity before any real experiment.

## Final analysis

POST /api/ab-analyses with:
    {"plan_id":1,"control_n":1000,"treatment_n":1000,"control_successes":300,"treatment_successes":350,"attestations":{"randomized":true,"independent_units":true,"fixed_horizon_no_peeking":true,"complete_outcomes":true},"evidence_ids":[2]}

Use the actual registered plan ID and real aggregate denominators; sample sizes must match the fixed horizon exactly. Successes cannot exceed denominators. All four attestations are required booleans. One final analysis is permitted per plan. No API edits or repeated tests. If a design deviates from the plan, record descriptive observations separately; do not invent replacement plans to obtain significance.

## Methods

Rates are successes divided by arm size. Difference is treatment minus control; relative change divides by the control rate and is null at zero baseline. If all design assumptions are attested, the independent-proportions Newcombe interval combines individual Wilson score limits at the registered 1-alpha confidence level. A two-sided pooled proportion z test is reported only if all attestations are true and each of the four pooled expected cell counts is at least five; otherwise p and z are null with reasons. Sparse cases can still have a conditional score interval when all assumptions are attested. False attestations suppress both interval and test.

The signal is difference_detected at p <= alpha, difference_not_detected otherwise, or inference_unavailable. The practical criterion is true only if the test detects a difference and the favorable endpoint of the interval nearest zero is strictly positive and at least the registered minimum effect (for lower-is-better use the negated upper limit). It is null when the test is unavailable. This conservative rule is not a formal separate test of a nonzero margin. No result authorizes a product change. Non-significance is not equivalence, and a small p value is not a probability the hypothesis is true.

The illustrative 300/1000 versus 350/1000 gives 30% vs 35%, +5 percentage points, about +16.7% relative, conditional 95% interval about +0.9 to +9.1 percentage points, and two-sided p about 0.017. These are hypothetical data, not observed Netflix performance.

## Limits

Unverified aggregate data and attestations, a single binary endpoint, no sequential testing, no multiple comparisons adjustment, no covariate adjustment, no clustered or paired observations, no sample-ratio mismatch test, no guardrails and no causal validation. A reviewer must evaluate design, metric quality, uncertainty, experiment integrity and competing outcomes before making any human decision. Use a validated statistical workflow for actual experiments.
