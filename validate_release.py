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
from unittest.mock import patch
from connector_client import push

import app
from operations import copy_verified, verify
from runtime import BoundedServer

@contextmanager
def service(path, tokens, workspace_json=""):
    named=json.dumps([{"name":role+"-demo","role":role,"token":tokens[role]}
                      for role in ("researcher","reviewer","viewer")])
    server=BoundedServer(("127.0.0.1",0),app.handler(path,tokens["admin"],named,workspace_json))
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
        call.base=base
        yield call
    finally:
        server.shutdown()
        server.server_close()
        thread.join()

def require(condition,message):
    if not condition:
        raise RuntimeError(message)

def validate():
    # Disable provider transport even if the calling environment enables it.
    with patch("model_gateway.complete",side_effect=AssertionError("Offline validation forbids external model calls")) as provider:
        report=validate_offline()
        require(not provider.called,"Unexpected external model invocation")
        return report

def validate_offline():
    checks=[]
    def passed(name):
        checks.append({"name":name,"status":"pass"})
    tokens={role:secrets.token_urlsafe(32) for role in ("admin","researcher","reviewer","viewer","peer_admin","connector")}
    with tempfile.TemporaryDirectory(prefix="researchos-validation-") as directory:
        root=Path(directory)
        source=root/"source.db"
        destination=root/"destination.db"
        snapshot=root/"snapshot.db"
        restored=root/"restored.db"
        app.init(source)
        app.init(destination)
        peer_config=json.dumps([{"name":"validation_peer","db":str(destination),"admin_token":tokens["peer_admin"],
            "principals":[{"name":"validation_source","role":"connector","token":tokens["connector"]}]}])
        with service(source,tokens,peer_config) as api:
            require(api("/ready",role=None)["status"]=="ready","Readiness failed")
            api("/api/state",role=None,expected=401)
            api("/api/demo",{},role="viewer",expected=403)
            require(api("/api/capabilities",role="viewer")["api_version"]=="2.3","Unexpected API version")
            passed("readiness, version discovery and role enforcement")

            require(api("/api/demo",{})["loaded"],"Demo not loaded")
            require(not api("/api/demo",{})["loaded"],"Demo replay not idempotent")
            found=api("/api/search",{"question":"findability","retrieval_mode":"concept"},role="viewer")
            ids=[row["id"] for row in found["results"]]
            require(ids==[1,2],"Unexpected retrieval")
            brief=api("/api/briefs",{"question":"findability","retrieval_mode":"concept"},role="researcher")
            require([e["id"] for e in brief["evidence"]]==ids,"Brief provenance failed")
            passed("fictional ingestion, concept retrieval and brief provenance")

            hybrid=api("/api/search",{"question":"findability","retrieval_mode":"hybrid"},role="viewer")
            require([r["id"] for r in hybrid["results"]]==ids,"Hybrid retrieval differs")
            require(all("ranking_explanation" in r for r in hybrid["results"]),"Ranking explanations missing")
            api("/api/search-index",role="viewer",expected=403)
            index=api("/api/search-index",{"confirm_rebuild":True})
            require(index["coverage_matches"] and index["indexed_count"]==3,"Index coverage failed")
            require(api("/api/search",{"question":"findability","retrieval_mode":"hybrid"},role="viewer")==hybrid,"Rebuild changed ranking")
            passed("hybrid indexed retrieval and authorized rebuild")

            draft=api("/api/grounded-drafts",{"question":"findability","retrieval_mode":"hybrid"},role="researcher")
            require(len(draft["claims"])==2 and all(c["quote_verified"] for c in draft["claims"]),"Grounded claims invalid")
            judgments=[{"claim_id":c["claim_id"],"verdict":"supported"} for c in draft["claims"]]
            claim_review=api("/api/claim-reviews",{"draft_id":draft["id"],"judgments":judgments,"rationale":"Fictional source review"},role="reviewer")
            require(claim_review["supported_fraction"]==1,"Claim review failed")
            passed("grounded drafting and separate claim review")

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

            ab=api("/api/ab-plans",{"title":"Fictional A/B","hypothesis":"Higher completion","metric":"Completion","unit":"Participant",
                "direction":"higher","control_n":1000,"treatment_n":1000,"alpha":0.05,"minimum_effect":0.005,"evidence_ids":[1]},role="researcher")
            final={"plan_id":ab["id"],"control_n":1000,"treatment_n":1000,"control_successes":300,"treatment_successes":350,
                "attestations":{"randomized":True,"independent_units":True,"fixed_horizon_no_peeking":True,"complete_outcomes":True},"evidence_ids":[2]}
            analysis=api("/api/ab-analyses",final,role="researcher")
            require(analysis["practical_threshold_supported"] and analysis["status"]=="awaiting_human_interpretation","A/B result failed")
            api("/api/ab-analyses",final,role="researcher",expected=400)
            passed("registered binary experimentation and single final analysis")

            objective=api("/api/strategic-objectives",{"title":"Fictional discovery objective","description":"Explore discovery completion",
                "metric":"Completion","unit":"fraction","direction":"higher","baseline":0.3,"target":0.4,
                "baseline_on":"2000-01-01","target_on":"2099-01-01","evidence_ids":[1]},role="researcher")
            api("/api/kpi-observations",{"objective_id":objective["id"],"observed_on":"2000-01-02","value":0.35,
                "method":"Fictional aggregate","evidence_ids":[2]},role="researcher")
            initiative=api("/api/strategic-initiatives",{"objective_id":objective["id"],"title":"Explore filters","hypothesis":"Better discovery",
                "ratings":{"alignment":5,"impact":4,"evidence_strength":3,"feasibility":4},"rationale":"Synthetic score",
                "record_ids":[analysis["id"],claim_review["id"]],"evidence_ids":ids},role="researcher")
            api("/api/initiative-reviews",{"initiative_id":initiative["id"],"outcome":"prioritize_for_research","rationale":"Fictional review"},role="reviewer")
            portfolio=api("/api/portfolio",role="viewer")
            require(abs(portfolio["objectives"][0]["latest_observation"]["progress_fraction"]-0.5)<1e-9,"KPI progress failed")
            require(portfolio["initiatives"][0]["score"]==81 and portfolio["initiatives"][0]["review"]["outcome"]=="prioritize_for_research","Portfolio failed")
            passed("evidence-linked KPI portfolio and independent initiative review")

            plan=api("/api/pilot-plans",{"title":"Fictional discovery pilot","scope":"Synthetic validation only","mode":"concept","minimum_cases":2,"thresholds":{"precision_at_5":0.4,"recall_at_5":1,"no_match_accuracy":1}},role="researcher")
            evaluation=api("/api/evaluations",{"cases":[{"question":"findability","relevant_ids":ids},{"question":"zzzz-no-match","relevant_ids":[]}]},role="researcher")
            assessment={"plan_id":plan["id"],"evaluation_id":evaluation["id"],"checks":{"authorized_data":True,"security_review":True,"recovery_drill":True,"source_review":True},"outcome":"recommend_sandbox","rationale":"Fictional attestations for test only","evidence_ids":ids,"baseline_minutes":10,"observed_minutes":8,"measurement_method":"Hypothetical timing inputs"}
            api("/api/pilot-assessments",{**assessment,"checks":{**assessment["checks"],"security_review":False}},role="reviewer",expected=400)
            accepted=api("/api/pilot-assessments",assessment,role="reviewer")
            require(all(g["pass"] for g in accepted["gates"]),"Sandbox gates failed")
            passed("registered pilot criteria, evaluation and gated sandbox assessment")

            bundle=api("/api/exchange/export",{"source_system":"validation_source","evidence_ids":ids,"confirm_export":True},role="researcher")
            require(api("/api/me",role="connector")["workspace"]=="validation_peer","Wrong connector workspace")
            api("/api/state",role="connector",expected=403)
            api("/api/evidence/1",role="peer_admin",expected=404)
            require(push(api.base,tokens["connector"],bundle,kind="exchange",confirm=True)["created"]==2,"Connector exchange failed")
            require(push(api.base,tokens["connector"],bundle,kind="exchange",confirm=True)["created"]==0,"Exchange replay failed")
            require(api("/api/evidence/1",role="peer_admin")["shareable"]==0,"Unexpected sharing permission")
            require(api("/api/overview",role="peer_admin")["counts"]["evidence"]==2,"Peer evidence count failed")
            require(api("/api/overview")["counts"]["evidence"]==3,"Source isolation failed")
            require(api("/api/portfolio",role="peer_admin")["counts"]["objectives"]==0,"Portfolio leaked across workspaces")
            passed("same-server workspace isolation, scoped connector and idempotent exchange")

            policy={"evidence_id":1,"classification":"restricted","lifecycle":"archived","retention_review_on":"2000-01-01",
                    "preservation_hold":True,"shareable":False,"reason":"Synthetic policy change"}
            api("/api/lifecycle",policy,role="researcher",expected=403)
            api("/api/lifecycle",policy)
            require([r["id"] for r in api("/api/search",{"question":"findability","retrieval_mode":"hybrid"})["results"]]==[2],"Archived source retrieved")
            api("/api/exchange/export",{"source_system":"validation_source","evidence_ids":[1],"confirm_export":True},expected=400)
            require(api("/api/grounded-drafts",{"question":"findability","external":True,"consent":True})["status"]=="abstained","External abstention failed")
            require(api("/api/lifecycle")["review_due"]==1,"Retention queue failed")
            require(api("/api/evidence/1")["lifecycle"]=="archived","Historical inspection failed")
            passed("lifecycle policy, retrieval and external transfer restrictions")

            counts=api("/api/overview",role="viewer")["counts"]
            require(all(counts[k]==1 for k in ("briefs","experiments","decisions","workflows","reviews","evaluations","pilot_plans","pilot_assessments")),"Overview counts inconsistent")
            require(all(counts[k]==1 for k in ("claim_reviews","ab_plans","ab_analyses","strategic_objectives","kpi_observations","strategic_initiatives","initiative_reviews","lifecycle_events")),"Extended counts inconsistent")
            require(counts["grounded_drafts"]==2,"Draft count inconsistent")
            api("/api/metrics",role="viewer",expected=403)
            require(api("/api/metrics")["requests"]>0,"No service metrics")
            passed("executive counts and restricted operational metrics")
            api("/api/audit-integrity",role="viewer",expected=403)
            audit_checkpoint=api("/api/audit-integrity")["checkpoint"]
            require(audit_checkpoint["event_count"]==counts["audit_events"],"Audit coverage failed")
            copy_verified(source,snapshot)
        copy_verified(snapshot,restored)
        require(verify(snapshot)==verify(restored),"Recovery counts differ")
        with service(restored,tokens) as recovered:
            require(recovered("/api/overview",role="viewer")["counts"]==counts,"Restored overview differs")
            require(recovered("/api/audit-integrity")["checkpoint"]==audit_checkpoint,"Restored audit head differs")
            require(recovered("/api/search-index")["coverage_matches"],"Restored index coverage failed")
            require(recovered("/api/portfolio",role="viewer")["initiatives"][0]["id"]==initiative["id"],"Restored portfolio missing")
            require(recovered("/api/evidence/1")["lifecycle"]=="archived","Restored policy missing")
        passed("live snapshot, verified restore and recovered API")
    return {"version":"2.3","release_status":"reference_candidate","scenario":"isolated fictional reference validation",
            "checks":checks,"limitations":"No live model calls, browser automation, external third-party connectors, real security attestations, or production validation."}

if __name__=="__main__":
    print(json.dumps(validate(),indent=2))
