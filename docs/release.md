# Reference platform v2.0 candidate | Release checklist

## Reproduce

From the repository root with Python 3.11+:

    python -m unittest discover -s tests -v
    python validate_release.py
    node --check web/app.js
    docker build -t researchos-reference .

The integrated script starts ephemeral loopback services with temporary databases and randomly generated role tokens. It checks readiness, authorization, fictional evidence retrieval, briefs, review, experiment, decision, graph, pilot evaluation/acceptance, exchange, metrics and verified restoration. It prints only a scenario/check summary; no credentials or workspace content. It does not contact external AI providers. The CI container smoke additionally checks persistence after restart.

## Reference release gates

- Python regression suite passes.
- Integrated validation passes.
- JavaScript syntax check passes (not a browser UI test).
- Container builds and readiness/persistence smoke test passes.
- Documentation states independent status, security limitations and recovery procedure.
- Review the exact commit's GitHub Actions result before labeling the candidate as verified.

No automated GitHub release publication or production deployment is configured. The version number identifies this reference code milestone.

## Outstanding production gates

Enterprise SSO/MFA, per-record and tenant authorization, validated remote connectors, encryption and data retention/deletion, independent red-team/model evaluations, production monitoring, rate limits, load and recovery targets, managed encrypted offsite backups, TLS, browser end-to-end tests, legal and privacy review, licensing decision and operational approval. Live AI requests are optional and not verified by offline CI. There is no official Netflix integration or authorization.

## Rollback

Back up the database with the operations CLI before any upgrade. Restore to a new verified path with the service stopped and select a previously validated commit; do not overwrite a running database. Schema additions from earlier phases are additive, but rollback compatibility has not been comprehensively tested. Follow docs/operations.md.

The project is a reference implementation for synthetic and explicitly authorized local data, not enterprise-ready software.

## v1.9 additional acceptance checks

Run the full regression suite including strict JSON, request framing, principal budgets, role authorization and mocked provider transport tests; also run the synthetic index benchmark. Document results against the exact candidate commit. See [security acceptance](security-acceptance.md) for residual risks. These checks do not substitute for independent review or production sign-off.

## v2.0 candidate evidence and staged release

The integrated script now validates scoped connector ingestion on a second workspace in the same process, hybrid ranking and rebuild, claim review, fixed-horizon binary analysis, strategic KPI portfolio and lifecycle restrictions, with restored index, portfolio and policy checks. The optional model transport is explicitly blocked. CI publishes integrated.json and benchmark.json as synthetic artifacts for 14 days, keyed to the commit. A report passing is not equivalent to the whole CI run passing; check every job and the exact commit. No formal release tag, published container, independent security sign-off, or authorized Netflix deployment is implied by the candidate version.

Gates: (1) verified exact-commit CI and reviewed documentation for reference candidate; (2) authorized sponsor and agreed synthetic pilot criteria; (3) separate privacy/security/legal and technical approvals before authorized data; (4) production controls and independent validation before operational use. No progression beyond the reference gate occurs automatically. Use a private environment and a verified snapshot for any upgrade; stop the service before swapping a restored database. See engagement.md.

## v2.2 protection checks

Install requirements-backup.txt before running the full regression suite. Encrypted snapshot tests cover tamper detection, wrong key, file permissions, no-clobber restore, rotation and SQLite verification. The dependency is not a fully pinned production lockfile. Encrypted backup support does not satisfy live storage encryption, KMS/HSM, escrow, rotation schedules or enterprise data protection sign-off.

## v2.3 audit acceptance

Regression and integrated validation cover chain consistency, transactional rollback, retained prefix verification, role controls and restored audit head. Separately trusted checkpoint retention and independent audit review are operational requirements, not implemented external services.

## v2.4 deployment validation

Static deployment contract tests run with the Python suite. CI renders Kustomize resources and runs scripts/kind_smoke.sh in a new disposable cluster with a locally built image, validates authentication and readiness, then replaces the pod and checks PVC and audit checkpoint persistence. The exact CI result must be checked before claiming this scenario passed. Default kind networking does not establish NetworkPolicy enforcement, production storage behavior, external TLS, availability or real cloud authorization.
