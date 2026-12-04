"""Run an isolated, offline end-to-end reference platform validation.

Uses temporary databases, ephemeral loopback ports and generated credentials.
Never touches a configured workspace or calls the optional model provider.
"""
import json
import secrets
import tempfile
import threading
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path

import app
from operations import copy_verified, verify
from runtime import BoundedServer

@contextmanager
def service(path, tokens):
    named=json.dumps([{"name":role+"-demo","role":role,"token":tokens[role]}
                      for role in ("researcher","reviewer","viewer")])
    server=BoundedServer(("127.0.0.1",0),app.handler(path,tokens["admin"],named))
    thread=threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    try:
        base="http://127.0.0.1:"+str(server.server_port)
        # Disable environment HTTP proxies even for local test traffic.
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        def call(route, data=None, role="admin", expected=200):
            headers={}
            if role is not None:
                headers["Authorization"]="Bearer "+tokens[role]
            if data is not None:
                headers["Content-Type"]="application/json"
            request=urllib.request.Request(base+route,
                data=None if data is None else json.dumps(data).encode(),headers=headers)
            try:
                with opener.open(request,timeout=15) as response:
                    status=response.status
                    result=json.load(response)
            except urllib.error.HTTPError as response:
                status=response.code
                result=json.load(response)
            require(status==expected,route+" returned "+str(status)+"; expected "+str(expected))
            return result
        yield call
    finally:
        server.shutdown()
        server.server_close()
        thread.join()

def require(condition,message):
    if not condition:
        raise RuntimeError(message)

def validate():
    checks=[]
    def passed(name):
        checks.append({"name":name,"status":"pass"})
    tokens={role:secrets.token_urlsafe(32) for role in ("admin","researcher","reviewer","viewer")}
    with tempfile.TemporaryDirectory(prefix="researchos-validation-") as directory:
        root=Path(directory)
        source=root/"source.db"
        destination=root/"destination.db"
        snapshot=root/"snapshot.db"
        restored=root/"restored.db"
        app.init(source)
        app.init(destination)
        with service(source,tokens) as api:
            require(api("/ready",role=None)["status"]=="ready","Readiness failed")
            api("/api/state",role=None,expected=401)
            api("/api/demo",{},role="viewer",expected=403)
            require(api("/api/capabilities",role="viewer")["api_version"]=="1.9","Unexpected API version")
            passed("readiness, version discovery and role enforcement")

            require(api("/api/demo",{})["loaded"],"Demo not loaded")
            require(not api("/api/demo",{})["loaded"],"Demo replay not idempotent")
            found=api("/api/search",{"question":"findability","retrieval_mode":"concept"},role="viewer")
            ids=[row["id"] for row in found["results"]]
            require(ids==[1,2],"Unexpected retrieval")
            brief=api("/api/briefs",{"question":"findability","retrieval_mode":"concept"},role="researcher")
            require([e["id"] for e in brief["evidence"]]==ids,"Brief provenance failed")
            passed("fictional ingestion, concept retrieval and brief provenance")

            workflow=api("/api/workflows",{"question":"findability","retrieval_mode":"concept"},role="researcher")
            review={"workflow_id":workflow["id"],"reviewer":"Fictional reviewer","outcome":"accepted_for_analysis","rationale":"Synthetic sources inspected"}
            api("/api/workflow-reviews",review,role="researcher",expected=403)
            reviewed=api("/api/workflow-reviews",review,role="reviewer")
            api("/api/workflow-reviews",review,role="reviewer",expected=400)
            require(reviewed["actor"]=="reviewer-demo","Actor attribution failed")
            experiment=api("/api/experiments",{"name":"Fictional discovery test","metric":"rate","control":0.31,"treatment":0.34,"control_n":100,"treatment_n":100,"evidence_ids":[2]},role="researcher")
            require(abs(experiment["difference"]-0.03)<1e-9,"Descriptive comparison failed")
            decision=api("/api/decisions",{"title":"Continue synthetic research","reviewer":"Fictional reviewer","rationale":"More evidence required","status":"proposed","evidence_ids":ids},role="reviewer")
            graph=api("/api/graph",role="viewer")
            require({"source":"record:"+str(reviewed["id"]),"relation":"reviews","target":"record:"+str(workflow["id"])} in graph["edges"],"Review graph link missing")
            require({"source":"record:"+str(decision["id"]),"relation":"references","target":"evidence:1"} in graph["edges"],"Decision provenance missing")
            passed("orchestration, separate human review, experiment and decision graph")

            plan=api("/api/pilot-plans",{"title":"Fictional discovery pilot","scope":"Synthetic validation only","mode":"concept","minimum_cases":2,"thresholds":{"precision_at_5":0.4,"recall_at_5":1,"no_match_accuracy":1}},role="researcher")
            evaluation=api("/api/evaluations",{"cases":[{"question":"findability","relevant_ids":ids},{"question":"zzzz-no-match","relevant_ids":[]}]},role="researcher")
            assessment={"plan_id":plan["id"],"evaluation_id":evaluation["id"],"checks":{"authorized_data":True,"security_review":True,"recovery_drill":True,"source_review":True},"outcome":"recommend_sandbox","rationale":"Fictional attestations for test only","evidence_ids":ids,"baseline_minutes":10,"observed_minutes":8,"measurement_method":"Hypothetical timing inputs"}
            api("/api/pilot-assessments",{**assessment,"checks":{**assessment["checks"],"security_review":False}},role="reviewer",expected=400)
            accepted=api("/api/pilot-assessments",assessment,role="reviewer")
            require(all(g["pass"] for g in accepted["gates"]),"Sandbox gates failed")
            passed("registered pilot criteria, evaluation and gated sandbox assessment")

            bundle=api("/api/exchange/export",{"source_system":"validation_source","evidence_ids":ids,"confirm_export":True},role="researcher")
            with service(destination,tokens) as other:
                require(other("/api/exchange/import",bundle,role="researcher")["created"]==2,"Exchange failed")
                require(other("/api/exchange/import",bundle,role="researcher")["created"]==0,"Exchange replay failed")
                require(other("/api/evidence/1",role="viewer")["shareable"]==0,"Unexpected sharing permission")
            passed("versioned cross-workspace exchange and privacy defaults")

            counts=api("/api/overview",role="viewer")["counts"]
            require(all(counts[k]==1 for k in ("briefs","experiments","decisions","workflows","reviews","evaluations","pilot_plans","pilot_assessments")),"Overview counts inconsistent")
            api("/api/metrics",role="viewer",expected=403)
            require(api("/api/metrics")["requests"]>0,"No service metrics")
            passed("executive counts and restricted operational metrics")
            copy_verified(source,snapshot)
        copy_verified(snapshot,restored)
        require(verify(snapshot)==verify(restored),"Recovery counts differ")
        with service(restored,tokens) as recovered:
            require(recovered("/api/overview",role="viewer")["counts"]==counts,"Restored overview differs")
        passed("live snapshot, verified restore and recovered API")
    return {"version":"1.9","scenario":"isolated fictional reference validation",
            "checks":checks,"limitations":"No live model calls, browser automation, external connectors, real security attestations, or production validation."}

if __name__=="__main__":
    print(json.dumps(validate(),indent=2))
