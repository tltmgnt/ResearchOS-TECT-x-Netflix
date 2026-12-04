# Local identity and integration adapter (v0.5)

## Configure

The existing RESEARCHOS_TOKEN is the local-admin identity. Optionally supply RESEARCHOS_PRINCIPALS as a secret environment variable containing a JSON array of objects with name, role and token. Generate independent random URL-safe tokens (at least 24 characters; 32 random bytes recommended). Example structure, deliberately non-working placeholder:

    [{"name":"analyst-a","role":"researcher","token":"REPLACE_WITH_RANDOM_SECRET"}]

Never commit actual credentials. Duplicate names/tokens, unknown roles and malformed configuration fail startup. Restart after configuration changes. Docker Compose passes the variable through. GET /api/me identifies the current credential.

| Role | Read/search | Ingest/import/local briefs/experiments/workflows | Review/decisions | Demo/external briefs/shareability |
|---|---|---|---|---|
| viewer | yes | no | no | no |
| researcher | yes | yes | no | no |
| reviewer | yes | no | yes | no |
| admin | yes | yes | yes | yes |

All roles read the entire single workspace, including audit events. This is local bearer authentication, not enterprise SSO, not MFA and not row-level access. Role enforcement is server-side; the dashboard may display controls that a role cannot use (403). Authenticated actor names are separate from self-reported reviewer display names. No real-world identity verification is performed.

## Offline adapter

POST /api/import accepts {"source_system":"research_export","items":[{"external_id":"r1","title":"Fictional note","source":"synthetic://r1","body":"Discovery note"}]}. Max 50 items and existing 128 KiB request limit. Only admin/researcher may import. All records are non-shareable. No URL retrieval or remote calls take place. The import source-system/external-ID pair is unique; repeating the same normalized payload returns the existing ID, conflicting payloads reject and roll back the whole batch. An audit event records each successful batch attempt. Source identifiers are supplied by the caller, not independently verified.

Production integration requires authorized source contracts, managed secrets, SSO, scoped tenant/data access and privacy approval. No Netflix integration or approval exists.

## v1.1 connector service principal

A connector role is distinct from the four human-oriented roles above. Its name must be a lowercase valid source namespace. It can only GET /api/me and /api/capabilities and POST /api/import and /api/exchange/import, with source_system equal to that name. It has no general workspace read or search permission. See [connector guide](connectors.md).

## v1.4 workspace scoping

Every configured token is bound to one workspace. Names may repeat across workspaces, but tokens and database files must be distinct. Administrators manage only their own workspace through the API. GET /api/me includes workspace. Existing within-workspace role and read permissions are unchanged. See [workspace guide](workspaces.md).

## v2.1 federated API access

Optional introspection adds mapped non-admin human principals with exact subject/workspace binding and explicit route allowlists. No role escalation from provider claims. See federation.md. The existing local credentials are unchanged; no browser login or SSO is provided.
