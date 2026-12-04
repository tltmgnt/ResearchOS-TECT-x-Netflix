# Evidence lifecycle governance (v1.3)

## Policy

Every evidence row has classification (internal or restricted), lifecycle (active or archived), retention_review_on (ISO date or null), preservation_hold (boolean) and existing shareable status. Legacy and new evidence default to internal, active, no review date and no hold. Previously granted sharing flags are preserved during migration. Imports cannot grant external sharing.

An administrator can POST /api/lifecycle with:
    {"evidence_id":1,"classification":"restricted","lifecycle":"active","retention_review_on":"2027-01-01","preservation_hold":true,"shareable":false,"reason":"Fictional preservation review"}

All fields are required. A complete policy change records before/after values, actor and rationale as an immutable API record and audit event. Explicit shareable=true is rejected for restricted, archived or held evidence. Administrators may release holds, reclassify and reactivate evidence with a recorded reason; no legal approval process is implied.

## Enforcement

Archived evidence is omitted from new lexical/concept retrieval, including briefs, workflows, grounded drafts and evaluations. Restricted and held active evidence remains searchable locally but is excluded from external model retrieval. Explicit evidence exchange exports reject any archived, restricted or held selection atomically. A previously initiated read or external request may finish; policy changes do not revoke external copies. Direct evidence inspection, historical records and graph remain readable to existing workspace readers. Record exports and backups may still include restricted material. No per-record access boundary, DLP, secure deletion or encryption is implemented.

GET /api/lifecycle is administrator-only. It reports counts, preservation holds and review dates on or before the current UTC date; at most 100 due rows are shown, with a truncation indicator. Review dates are advisory, not automatic expiry or deletion. Held evidence is included so reviewers can see the hold. Archive is reversible.

## Operations

Back up before upgrade, run the application once to migrate older databases, then verify a new snapshot. Older snapshots need the application migration before v1.3 verification. Review classification, consent, scope, retention policy and legal requirements with authorized owners. This reference platform does not certify GDPR, CCPA or other legal compliance. Do not use actual Netflix or personal data.
