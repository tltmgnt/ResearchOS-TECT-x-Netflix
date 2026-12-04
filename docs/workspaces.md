# Local workspace isolation (v1.4)

The default workspace uses RESEARCHOS_DB, RESEARCHOS_TOKEN and RESEARCHOS_PRINCIPALS as before. Optional RESEARCHOS_WORKSPACES is a secret JSON array with up to 15 additional objects containing exactly name, db, admin_token and principals (array of existing named-principal objects). Example shape (placeholders are deliberately invalid secrets):

    [{"name":"studio_b","db":"/private/data/studio-b.db","admin_token":"REPLACE_WITH_RANDOM_SECRET","principals":[]}]

Use a trusted private data directory, distinct files, and unique random credentials across every workspace. Never commit configuration. With Docker use paths inside /data. Restart after configuration changes. All files are initialized and bound by a workspace marker before serving. Existing unbound databases are bound on first startup. Duplicate names, tokens, resolved paths and existing file aliases fail configuration; a database already bound under another name is rejected. Do not rename or move a database to a different workspace name without an explicit operator migration plan. A restore must retain its original workspace binding.

## Request isolation

A bearer credential resolves to one workspace and role. No request header, query parameter or JSON workspace selector can override it. GET /api/me and /api/capabilities report the credential's workspace. Evidence IDs and record IDs are local, may overlap between workspaces and must not be treated as global identifiers. Admins have no cross-workspace API privilege. Connector credentials are also workspace-scoped and retain their source namespace constraint. No workspace listing is exposed. Authentication failures and public probes are not included in tenant metrics; authenticated request metrics are workspace-local. Public readiness checks all configured databases and returns only ready/not_ready.

Use different browser sessions or profiles for sensitive workspaces. Changing the dashboard token clears displayed results and forms and invalidates pending API responses; downloaded files and other browser history are not erased. The client is not a hardened isolation boundary.

## Federation and operations

There is no shared index, automatic synchronization or cross-workspace analytics. Explicit versioned exchange can move selected eligible evidence only with separately authorized export and import operations; imported data remains non-shareable. Choose a unique source namespace per origin. Back up each database separately using the operations CLI, protect snapshots and retain original bindings on restore. The same runtime, OS user, provider configuration and resource pool are shared, so an outage or compromise may affect all workspaces. Deploy separate processes and infrastructure for mutually untrusted tenants. Per-record authorization, enterprise federation, tenant-specific encryption keys and independent security review remain outstanding.
