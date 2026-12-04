# Evidence exchange contract v1.0

GET /api/capabilities returns format, version, size limits and the current role's exchange permissions. All exchange API calls require a bearer token; export and import require admin or researcher.

## Export

POST /api/exchange/export with {"source_system":"workspace_a","evidence_ids":[1,2],"confirm_export":true}.

Select 1–50 unique existing evidence IDs. Assign a stable, unique source_system namespace to each originating workspace (not a real service identity). The export returns the envelope defined in contracts/evidence-exchange-v1.schema.json. IDs are sorted ascending and become evidence:<id>. Bundle size is bounded by the 128 KiB import limit when serialized with the server's JSON encoding. Split larger selections. No records, decisions, audits, credentials or shareability flags are exported.

## Import

POST the envelope directly to /api/exchange/import. The importer rejects unknown versions, extra envelope/item fields, invalid checksums and conflicting existing source-system/external-ID pairs. The existing batch adapter enforces item validation, atomic writes and idempotency. The returned ID mapping identifies destination evidence. All imported records are non-shareable. Re-exporting from another workspace creates a new origin namespace and local IDs; this is not global deduplication or synchronization.

## Canonical checksum

Remove the sha256 field. Serialize the remaining envelope using Python json.dumps with sort_keys=True, separators=(",",":"), ensure_ascii=True, allow_nan=False. Hash the resulting ASCII bytes using SHA-256 and encode lowercase hexadecimal. Array order is preserved. The schema documents structural constraints; runtime also enforces byte limits, unique external IDs and normalized content constraints. The checksum is not a signature and does not establish source authenticity.

## Security and acceptance

Bundles contain plaintext full evidence and require authorized handling. Use only fictional or approved data, avoid Git and public channels, verify origin independently and apply retention policy. No network calls are made. Tests cover cross-workspace Unicode round trips, role permissions, tampering, version rejection, size limits and replay. Real enterprise APIs require approved contracts, authentication and security review.
