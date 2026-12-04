# Scoped evidence integration (v1.1)

The independent reference API supports operator-initiated evidence pushes. No Netflix or third-party connector, credentials, service contract or authorization is provided.

## Configure the destination

Add a named principal to RESEARCHOS_PRINCIPALS with role connector and name equal to a stable source namespace, for example source_a. Generate a unique random URL-safe token and store it as a secret. Do not commit it. Restart the local server after changing configured principals.

A connector can discover its identity and capabilities and submit batches or exchange bundles. It cannot read workspace content, search, export, access metrics, create decisions or use external AI. Imports are non-shareable and deduplicated by source_system/external_id. Human-oriented roles still have workspace-wide read access. The namespace is bound to a configured credential, not a verified external organization.

## Transfer

Prepare a fictional or otherwise explicitly authorized JSON file using the batch schema in docs/identity.md or exchange contract in docs/exchange.md. Set RESEARCHOS_CONNECTOR_TOKEN securely in the client's environment (not in Git or command arguments). For a running local instance:

    python connector_client.py --destination http://127.0.0.1:8080 --file /path/to/authorized-batch.json --confirm-authorized-transfer

For a versioned exchange envelope, add --kind exchange. The source_system must match the connector principal name. The client supports API v1.1, v1.2 and v1.3 and checks supported role, namespace and envelope format before submission. It prints only a success status and number of newly created records. Replay of unchanged batches is idempotent; changed content under an existing external ID is rejected.

The client supports certificate-validated HTTPS for separately authorized endpoints, and plain HTTP only on literal loopback. It rejects URL credentials, non-origin URLs, redirects and environment proxies. No automatic retries; if a request fails after submission, inspect destination records before retrying. The reference HTTP server is not suitable for internet exposure, and no remote TLS endpoint has been deployed.

## Enterprise engagement gates

Obtain an authorized technical owner, source export contract, data classification, retention and deletion policy, identity federation and scoped authorization requirements, ingress/egress controls, independent security assessment and test environment before connecting a real source. Agree a pilot and acceptance criteria using docs/pilot.md. No live external source or production deployment is verified by the local regression tests.
