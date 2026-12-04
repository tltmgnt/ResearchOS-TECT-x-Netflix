#!/usr/bin/env bash
# Creates and deletes only an isolated disposable kind cluster. Never points at a real cluster.
set -euo pipefail
cd "$(dirname "$0")/.."
command -v kind >/dev/null
command -v kubectl >/dev/null
command -v docker >/dev/null
name="researchos-ci-$$"
context="kind-$name"
namespace="researchos-sandbox"
tmp="$(mktemp -d)"
chmod 700 "$tmp"
export KUBECONFIG="$tmp/kubeconfig"
pf=""
cleanup() {
  if [[ -n "$pf" ]]; then kill "$pf" 2>/dev/null || true; wait "$pf" 2>/dev/null || true; fi
  kind delete cluster --name "$name" >/dev/null 2>&1 || true
  rm -rf "$tmp"
}
if kind get clusters | grep -Fxq "$name"; then
  rm -rf "$tmp"
  echo "Disposable cluster name already exists; refusing to modify it" >&2
  exit 1
fi
trap cleanup EXIT
kind create cluster --name "$name" --wait 120s
k() { kubectl --context "$context" "$@"; }
n() { k -n "$namespace" "$@"; }
kind load docker-image researchos-reference:2.4 --name "$name"
k apply -f deploy/kubernetes/namespace.json
python -c 'import secrets; print(secrets.token_urlsafe(32),end="")' > "$tmp/token"
chmod 600 "$tmp/token"
n create secret generic researchos-access --from-file=RESEARCHOS_TOKEN="$tmp/token"
k apply -k deploy/kubernetes
n rollout status deployment/researchos --timeout=300s
n wait --for=jsonpath='{.status.phase}'=Bound pvc/researchos-data --timeout=60s
token="$(cat "$tmp/token")"
start_forward() {
  n port-forward --address 127.0.0.1 service/researchos 18081:8080 > "$tmp/forward.log" 2>&1 &
  pf=$!
  for _ in $(seq 1 30); do
    if ! kill -0 "$pf" 2>/dev/null; then cat "$tmp/forward.log" >&2; return 1; fi
    if grep -q 'Forwarding from 127.0.0.1:18081' "$tmp/forward.log" && curl --noproxy '*' -fsS --max-time 3 http://127.0.0.1:18081/ready >/dev/null; then return 0; fi
    sleep 1
  done
  cat "$tmp/forward.log" >&2
  return 1
}
stop_forward() {
  kill "$pf" 2>/dev/null || true
  wait "$pf" 2>/dev/null || true
  pf=""
}
api() { curl --noproxy '*' -fsS --max-time 10 -H "Authorization: Bearer $token" "$@"; }
start_forward
code="$(curl --noproxy '*' -sS --max-time 5 -o /dev/null -w '%{http_code}' http://127.0.0.1:18081/api/state)"
test "$code" = 401
api -H 'Content-Type: application/json' -d '{}' http://127.0.0.1:18081/api/demo | python -c 'import json,sys; assert json.load(sys.stdin)["loaded"]'
api http://127.0.0.1:18081/api/audit-integrity > "$tmp/before.json"
old="$(n get pod -l app.kubernetes.io/name=researchos -o jsonpath='{.items[0].metadata.uid}')"
stop_forward
n rollout restart deployment/researchos
n rollout status deployment/researchos --timeout=300s
new="$(n get pod -l app.kubernetes.io/name=researchos -o jsonpath='{.items[0].metadata.uid}')"
test -n "$new"
test "$old" != "$new"
start_forward
api http://127.0.0.1:18081/api/overview | python -c 'import json,sys; assert json.load(sys.stdin)["counts"]["evidence"]==3'
api http://127.0.0.1:18081/api/audit-integrity > "$tmp/after.json"
python - "$tmp/before.json" "$tmp/after.json" <<'PY'
import json,sys
with open(sys.argv[1]) as a,open(sys.argv[2]) as b:
    assert json.load(a)["checkpoint"]==json.load(b)["checkpoint"]
print("Kubernetes synthetic smoke: readiness, auth, PVC persistence and audit head passed")
PY
