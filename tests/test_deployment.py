"""Static repository contract checks, not a substitute for Kubernetes admission."""
import json
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]/"deploy"/"kubernetes"
def load(name):
    return json.loads((ROOT/name).read_text())

class DeploymentContractTest(unittest.TestCase):
    def test_single_writer_and_persistence(self):
        deployment=load("deployment.json")["spec"]
        pod=deployment["template"]["spec"]
        self.assertEqual(deployment["replicas"],1)
        self.assertEqual(deployment["strategy"],{"type":"Recreate"})
        self.assertEqual(deployment["selector"]["matchLabels"],deployment["template"]["metadata"]["labels"])
        self.assertEqual(load("pvc.json")["spec"]["accessModes"],["ReadWriteOnce"])
        self.assertEqual(pod["volumes"][0]["persistentVolumeClaim"]["claimName"],load("pvc.json")["metadata"]["name"])
        self.assertIn({"name":"data","mountPath":"/data"},pod["containers"][0]["volumeMounts"])
    def test_restricted_runtime_and_no_public_service(self):
        pod=load("deployment.json")["spec"]["template"]["spec"]
        c=pod["containers"][0]
        self.assertFalse(pod["automountServiceAccountToken"])
        self.assertFalse(load("service-account.json")["automountServiceAccountToken"])
        self.assertTrue(pod["securityContext"]["runAsNonRoot"])
        self.assertEqual(pod["securityContext"]["seccompProfile"]["type"],"RuntimeDefault")
        self.assertFalse(c["securityContext"]["allowPrivilegeEscalation"])
        self.assertTrue(c["securityContext"]["readOnlyRootFilesystem"])
        self.assertEqual(c["securityContext"]["capabilities"]["drop"],["ALL"])
        self.assertEqual(load("service.json")["spec"]["type"],"ClusterIP")
        policy=load("network-policy.json")["spec"]
        self.assertEqual(set(policy["policyTypes"]),{"Ingress","Egress"})
        self.assertEqual((policy["ingress"],policy["egress"]),([],[]))
        self.assertEqual(load("namespace.json")["metadata"]["labels"]["pod-security.kubernetes.io/enforce"],"restricted")
    def test_secret_and_probe_contract(self):
        c=load("deployment.json")["spec"]["template"]["spec"]["containers"][0]
        env={e["name"]:e for e in c["env"]}
        self.assertEqual(env["RESEARCHOS_TOKEN"]["valueFrom"]["secretKeyRef"],{"name":"researchos-access","key":"RESEARCHOS_TOKEN"})
        self.assertNotIn("value",env["RESEARCHOS_TOKEN"])
        self.assertEqual(env["RESEARCHOS_ENABLE_MODEL"]["value"],"0")
        self.assertEqual(env["RESEARCHOS_FEDERATION"]["value"],"")
        self.assertEqual(c["startupProbe"]["httpGet"]["path"],"/ready")
        self.assertEqual(c["readinessProbe"]["httpGet"]["path"],"/ready")
        self.assertEqual(c["livenessProbe"]["httpGet"]["path"],"/health")
        self.assertEqual(c["imagePullPolicy"],"Never")
        self.assertTrue(all(p.exists() for p in (ROOT/r for r in load("kustomization.yaml")["resources"])))
