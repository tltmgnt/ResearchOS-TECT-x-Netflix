# Operational runbook (v0.7)

Single-node local demo only. Do not expose to the internet.

## Deployment

Set a random RESEARCHOS_TOKEN and run docker compose up --build -d. The host port binds loopback only. The container uses a read-only root filesystem, writable named data volume, temporary filesystem, no added capabilities and restart-on-failure/exit unless manually stopped (unless-stopped policy). Inspect docker compose ps and docker compose logs. No production cluster is provisioned.

GET /health is liveness. GET /ready checks a read-only SQLite connection, expected tables and audit schema, plus a lightweight read. It does not prove write availability or full integrity. A 503 signals not ready or overload. RESEARCHOS_WORKERS (default 16, range 1–128) bounds active connection handlers. RESEARCHOS_SOCKET_TIMEOUT (default 15 seconds, range 1–120) is an inactivity timeout, not a total request deadline. SIGTERM/SIGINT stop acceptance and wait for active handlers. Compose allows 90 seconds before forced termination; long requests can exceed this. Overload responses sent before request handling are not included in application telemetry.

## Backup and recovery (host Python)

Use a private directory outside the repository and existing destination parent directories. For a host-run database:

    mkdir -m 700 ~/researchos-backups
    python operations.py backup researchos.db ~/researchos-backups/snapshot.db
    python operations.py verify ~/researchos-backups/snapshot.db
    python operations.py restore ~/researchos-backups/snapshot.db ~/researchos-backups/restored.db

The SQLite backup API supports a running source. Snapshot copies are verified with integrity_check, foreign_key_check and expected schema. Output is created with restrictive file permissions and published without overwrite via a same-filesystem hard link; the destination filesystem must support hard links. This is not a guarantee of power-loss durability. No credentials from environment configuration are copied.

For Compose, use a separately mounted private backup directory and an operator-controlled one-off container running operations.py with the same data volume; ensure its nonroot UID 65532 can write the backup directory. Do not copy a live SQLite database using a plain filesystem copy.

Restore always targets a new file. Verify before switching RESEARCHOS_DB to the restored path with the service stopped. Retain the original for rollback. For Docker, ensure the new file is in the data volume with suitable ownership before restarting. Never replace an active database. Use a disposable workspace for recovery drills.

## Incident response and release gates

On repeated 503s check resource pressure, active requests and disk availability. Do not retry mutations blindly after an ambiguous response; verify records first. Stop writes if integrity is suspect, preserve original files, and recover from a verified snapshot. Record incident timing, affected data and remediation. Define recovery point/time targets and test against them; no RPO/RTO is guaranteed.

CI runs unit tests, JS syntax check, container build and a local container readiness/persistence smoke test. This does not prove high availability, disaster recovery, load capacity, TLS, managed backups, secret rotation, or production security. External monitoring, backup encryption, retention, offsite copies and authorized deployment are separate gates.

## v2.2 optional encrypted snapshot workflow

Use the host-only protected_backup.py CLI with the optional requirements-backup.txt dependency and private encrypted staging. It supports authenticated backup/verification/restore and re-encryption using a separately generated key. Do not copy an active database out of a container using raw filesystem copy; use a verified snapshot under authorized protected storage or a host-accessible database. The existing container does not include this optional tool. See protected-backup.md. Existing operations.py output is plaintext.

## v2.3 audit integrity

Verify and retain checkpoints independently from workspace storage using audit_chain.py. If verification fails, stop writes and preserve original evidence and checkpoints; do not delete markers or rebuild the chain to mask discrepancies. Older backups require migration before current verification; preserve the original and document the first baseline. See audit-integrity.md.

## v2.4 deployment option

See kubernetes.md for an isolated, local kind sandbox, PVC persistence and controlled teardown. The app remains single-writer; do not scale replicas or use simultaneous writers to a shared database. Back up outside the PVC before upgrade. Namespace/PVC deletion may destroy the underlying data. Do not apply manifests to an unapproved cluster.
