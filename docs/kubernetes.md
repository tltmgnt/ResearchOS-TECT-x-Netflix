# Kubernetes sandbox deployment (v2.4)

This is infrastructure-as-code for a disposable local Kubernetes reference sandbox, not a hosted service or a production deployment. No Netflix cluster, cloud account or data is used. Do not apply to an unapproved context. The base deliberately disables external model and identity-provider access.

## Included resources

- Restricted Pod Security namespace researchos-sandbox.
- ServiceAccount with token automount disabled, no added RBAC privileges.
- Single replica Deployment using Recreate, non-root UID/GID 65532, RuntimeDefault seccomp, read-only root filesystem, dropped capabilities, resource requests/limits, bounded workers and 90-second graceful termination.
- 1 GiB ReadWriteOnce PVC using the cluster's default StorageClass; verify ownership and POSIX locking behavior. Only one application writer is supported.
- ClusterIP service on 8080, no ingress or public load balancer.
- Default-deny ingress and egress NetworkPolicy for the application pod. Enforcement depends on the cluster CNI. The default kind smoke does not prove policy enforcement.
- Startup/readiness checks on /ready and liveness on /health. The secret is referenced, not included.

JSON files are valid Kubernetes resource documents; kubectl kustomize renders the complete set. The local image policy Never intentionally avoids a registry pull. No real registry or cloud credentials are needed.

## Reproduce the disposable test

With Docker, Python 3.11+, kind, kubectl and curl installed on a trusted host:

    docker build -t researchos-reference:2.4 .
    kubectl kustomize deploy/kubernetes
    bash scripts/kind_smoke.sh

The smoke script creates a new named kind cluster with an isolated temporary KUBECONFIG, loads the local image, provisions a random synthetic token, applies the manifests, waits for rollout and checks the API over a localhost-only port-forward. It rejects unauthenticated reads, loads fictional demo records, replaces the pod, then checks the PVC-backed evidence and unchanged audit checkpoint. It tears down its disposable cluster and temporary token at exit. Port 18081 must be free. It requires a working default dynamic provisioner. CI uses the same script; no remote deployment occurs.

## Manual sandbox

Only use an explicitly selected disposable context, e.g. kind-researchos-local. Create it first, build/load the image with kind, then run:

    kubectl --context kind-researchos-local apply -f deploy/kubernetes/namespace.json
    kubectl --context kind-researchos-local -n researchos-sandbox create secret generic researchos-access --from-file=RESEARCHOS_TOKEN=/private/token-file
    kubectl --context kind-researchos-local apply -k deploy/kubernetes
    kubectl --context kind-researchos-local -n researchos-sandbox rollout status deployment/researchos
    kubectl --context kind-researchos-local -n researchos-sandbox port-forward --address 127.0.0.1 service/researchos 8080:8080

Use a private owner-only file containing a random URL-safe token (24–256 chars, no trailing newline), generated outside Git. Open http://127.0.0.1:8080 and paste the token. Only authorized cluster users should be permitted port-forward. A restricted CNI may require separately approved access for this testing path. Do not weaken policies for real data. Updating a secret requires a controlled pod restart; never commit the token.

## Storage, upgrades and rollback

SQLite assumes one writer, a suitable filesystem and durable storage. Do not scale above one replica, add HPA, force-delete pods, or mount the same PVC into a second running app. Recreate is not storage fencing. Use verified snapshots and independent checkpoints before upgrades; retain backup copies outside the PVC and encrypt them with separately managed keys where authorized. The app container does not contain the optional encrypted backup CLI. Review storage provisioning, fsGroup support, encryption at rest, reclaim policy and recovery before using data. Deleting the namespace or PVC can delete all data. Restore into a new verified volume with the service stopped. A deployment rollback does not roll back database schema or content.

## Outstanding cloud gates

No Terraform cloud provisioning, managed database, distributed queue, published image registry, digest-pinned image promotion, cluster-level secret encryption, ingress TLS, egress gateway, HA, storage fencing, autoscaling, production monitoring, independent security review or real cloud deployment is supplied. The resource defaults are illustrative, not load-tested capacity. Use a CNI that enforces policy and validate that separately. A successful kind smoke establishes a narrow local deployment path, not cloud reliability or production authorization.
