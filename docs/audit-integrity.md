# Audit integrity and governance evidence (v2.3)

Independent local reference implementation. This is not an immutable ledger, signature service, compliance certification or Netflix-authorized integration.

## Linkage and migration

Every existing application audit event contains id, action, target, created and actor. The new audit_chain table stores the previous digest and current digest; audit_chain_meta stores a random 128-bit chain identity, count, last ID and head. The SHA-256 digest covers canonical ASCII JSON with sorted keys, compact separators, version, chain identity, previous digest and all five event fields. The genesis digest uses the version, chain identity and genesis=true. Writes use the same SQLite transaction as audit and application changes. IDs must increase; gaps are allowed. The audit event itself remains unchanged for existing readers.

On first migration old audit events are linked in ID order. This establishes a baseline of what was present, not proof of prior authenticity. A marker prevents normal startup from silently rebaselining. Startup verifies existing chains; missing or inconsistent metadata fails initialization. Snapshot verification checks linkage and coverage in addition to existing integrity checks. Restore preserves the chain identity. Older snapshots need migration before current verification; preserve an original and document the baseline.

## Local verification

GET /api/audit-integrity is administrator-only. It reports a full-chain check, checkpoint metadata, count of distinct action names and explicit limitations, or HTTP 409 for detected inconsistency. It does not return event bodies. The dashboard exposes the same check. Verification scans all events; use an appropriate maintenance window for large databases. It is not continuous write-time integrity enforcement.

## Independently retained checkpoint

On a trusted host:
    python audit_chain.py checkpoint researchos.db > /private/independent-storage/checkpoint.json
    python audit_chain.py verify researchos.db --checkpoint /private/independent-storage/checkpoint.json

Use a new file for each checkpoint; shell redirection can overwrite an existing file. Retain the checkpoint on separately controlled storage outside the repository, with independent access controls, retention and timestamp/provenance records. The CLI does not sign or upload the checkpoint. A historical checkpoint can match a later chain prefix; unrelated chain identities, truncated prefixes and altered digests fail. Verification without an external checkpoint checks internal consistency only. A restored older snapshot may legitimately fail a newer checkpoint; investigate and document the recovery point rather than removing evidence.

## Governance use and limits

For an authorized pilot, independently retain checkpoints at approved milestones, correlate audit targets against source and decision records, review actor mappings, and record exceptions and recovery drills. Preserve both trusted checkpoints and original databases on mismatch. Stop writes and investigate before restoring a known-good snapshot. Do not silently rebaseline.

The chain covers audit metadata only, not record/evidence contents, every read, failed requests, provider activity or all administrator actions outside the application. A privileged database writer can recalculate an entire unkeyed chain and change its local head. A trusted external checkpoint helps detect changes to its anchored prefix, not events omitted before capture or changes after the prefix. No trusted timestamp, signature, HSM, independent log collector, legal retention guarantee or compliance verdict is provided. External immutability, signed checkpoints, complete event coverage and independent risk assessment remain deployment gates.
