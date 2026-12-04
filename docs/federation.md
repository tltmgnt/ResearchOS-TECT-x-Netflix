# Optional federated API identity (v2.1)

This reference adapter uses OAuth 2.0 token introspection (RFC 7662) to validate already-issued access tokens. It can be used with a suitably configured authorization server in an OIDC ecosystem, but it is not an OIDC relying-party login implementation. No discovery, authorization-code/PKCE flow, browser redirects, ID token validation, MFA enforcement, SCIM or automatic provisioning is implemented. No actual Netflix or enterprise IdP is configured.

## Configuration

Set RESEARCHOS_FEDERATION to a secret JSON object at deployment, or leave it empty to disable federation. Example with intentionally fictional values:

    {"issuer":"https://id.example.invalid","introspection_url":"https://id.example.invalid/introspect","audience":"researchos-api","client_id":"resource-client","client_secret":"REPLACE_WITH_SECRET","authorized_client_id":"approved-app","mappings":[{"subject":"stable-subject-id","workspace":"default","name":"fed-analyst","role":"researcher","routes":["GET /api/me","GET /api/capabilities","GET /api/state","GET /api/overview","GET /api/workflows","GET /api/portfolio","GET /api/evidence/{id}","POST /api/search"]}]}

Configure the actual issuer, resource audience, confidential introspection client credentials, permitted token-issuing client ID and stable subject using an authorized provider contract. Both URLs must use HTTPS and contain no embedded credentials, query or fragment. The trusted endpoint is fixed at startup, not selected by user input or token contents. Never commit secrets. Restart after configuration changes.

The provider must return active=true (boolean), exact iss, expected aud (string or string array), exact authorized client_id, nonexpired integer exp (Unix seconds), optional integer nbf not in the future, scope containing researchos.access, token_type Bearer and exact mapped sub. This is intentionally stricter than the minimum RFC response. Verify provider support and that only access tokens are accepted; no JWT signature validation is performed locally.

## Authorization and use

A subject maps to exactly one workspace, one unique local fed- principal name, and viewer/researcher/reviewer role. Admin and connector federation are disallowed. Explicit canonical METHOD /api/path routes must be allowed by the role; GET /api/evidence/{id} permits direct inspection of any evidence ID in that workspace. No provider role, group, email or workspace claim grants access. This is endpoint-level attenuation, not row-level access control. Audit uses the mapped name. The dashboard requires several read routes to refresh; narrower API-only mappings are supported.

For each API call, send Authorization: Bearer <access token> and X-ResearchOS-Auth: federated, or select federated access token mode in the local dashboard. Obtain tokens through an already approved client outside this application. Changing the dashboard auth mode clears the token and displayed state. Default mode remains local. Recognized local tokens are rejected in federated mode without contacting the provider. Unknown local-mode tokens never go to the provider. Do not paste other secrets in federated mode.

Introspection uses client_secret_basic over certificate-validated HTTPS, no redirects or environment proxies, a five-second socket timeout and 64 KiB response cap. There is no successful-token cache; revocation takes effect when the provider reports inactive. Provider failure yields 503, invalid/inactive/unmapped tokens yield 401, route denial yields 403, exhausted budgets yield 429. Global federation attempts are limited to burst 30 and 60/minute, with up to four simultaneous introspections. Mapped principals additionally use existing per-principal budgets. This is not a distributed or complete DoS defense; in-flight requests may finish.

## Acceptance

Tests mock provider responses and exercise actual local HTTP authorization, including expiration, wrong audience/issuer/client, unknown subjects, privilege claims, route attenuation, recognized-local-token protection and provider outages. No actual IdP or Netflix connectivity is validated. Before deployment obtain provider authorization, validate token semantics, use production TLS, secret rotation, independently reviewed SSO/MFA and revocation controls, and complete security/privacy/operational gates. The reference server remains local-only.
