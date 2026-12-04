import json
import os
import tempfile
import threading
import unittest
import urllib.request
import urllib.error
from unittest.mock import patch
from http.server import ThreadingHTTPServer
from pathlib import Path
import app

class HTTPTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=str(Path(self.tmp.name)/"test.db")
        app.init(self.path)
        self.token="test-token-long-enough-for-tests"
        self.researcher="researcher-test-secret-123456"
        self.reviewer="reviewer-test-secret-12345678"
        self.viewer="viewer-test-secret-1234567890"
        named=json.dumps([{"name":"research-a","role":"researcher","token":self.researcher},{"name":"review-a","role":"reviewer","token":self.reviewer},{"name":"view-a","role":"viewer","token":self.viewer}])
        self.server=ThreadingHTTPServer(("127.0.0.1",0),app.handler(self.path,self.token,named))
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        self.base="http://127.0.0.1:"+str(self.server.server_port)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.tmp.cleanup()

    def call(self,path,data=None,auth=True,token=None):
        headers={"Content-Type":"application/json"}
        if auth:
            headers["Authorization"]="Bearer "+(token or self.token)
        req=urllib.request.Request(self.base+path, data=None if data is None else json.dumps(data).encode(),headers=headers)
        try:
            with urllib.request.urlopen(req) as res:
                return res.status,json.load(res)
        except urllib.error.HTTPError as err:
            return err.code,json.load(err)

    def test_end_to_end(self):
        self.assertEqual(self.call("/health",auth=False)[0],200)
        self.assertEqual(self.call("/api/state",auth=False)[0],401)
        with urllib.request.urlopen(self.base+"/") as res:
            self.assertIn(b"ResearchOS-TECT",res.read())
        self.assertTrue(self.call("/api/demo",{})[1]["loaded"])
        self.assertFalse(self.call("/api/demo",{})[1]["loaded"])
        status,created=self.call("/api/evidence",{"title":"Discovery research","source":"synthetic://test","body":"Discovery improved in this fictional example."})
        self.assertEqual(status,200)
        i=created["id"]
        hits=self.call("/api/search",{"question":"discovery"})[1]["results"]
        self.assertIn(i,[h["id"] for h in hits])
        status,brief=self.call("/api/briefs",{"question":"discovery"})
        self.assertEqual(status,200)
        self.assertIn(i,[h["id"] for h in brief["evidence"]])
        status,experiment=self.call("/api/experiments",{"name":"Test","metric":"rate","control":0.3,"treatment":0.4,"control_n":100,"treatment_n":100,"evidence_ids":[i]})
        self.assertEqual(status,200)
        self.assertAlmostEqual(experiment["difference"],0.1)
        self.assertEqual(self.call("/api/decisions",{"title":"Review","reviewer":"Demo","rationale":"More evidence needed","status":"proposed","evidence_ids":[i]})[0],200)
        state=self.call("/api/state")[1]
        self.assertEqual(len(state["records"]),3)
        self.assertEqual(len(state["audit"]),7)
        app.init(self.path)
        self.assertEqual(len(self.call("/api/state")[1]["records"]),3)

    def test_validation_and_privacy(self):
        self.call("/api/demo",{})
        self.assertEqual(self.call("/api/briefs",{"question":"discovery","external":True})[0],400)
        self.assertEqual(self.call("/api/briefs",{"question":"discovery","external":True,"consent":True})[0],400)
        self.assertEqual(self.call("/api/briefs",{"question":"zzzz-no-match"})[0],400)
        self.assertEqual(self.call("/api/decisions",{"title":"x","reviewer":"y","rationale":"z","status":"approved","evidence_ids":[999]})[0],400)
        self.assertEqual(self.call("/api/evidence",{"title":"a","source":"b","body":"c","shareable":"true"})[0],400)
        self.assertEqual(self.call("/api/evidence",{"title":"a"},auth=False)[0],401)
        self.assertEqual(self.call("/api/unknown",{})[0],404)

    def test_overview_and_evidence_read(self):
        self.assertEqual(self.call("/api/overview",auth=False)[0],401)
        self.call("/api/demo",{})
        self.assertEqual(self.call("/api/evidence/1",auth=False)[0],401)
        self.assertEqual(self.call("/api/evidence/999")[0],404)
        self.assertIn("body",self.call("/api/evidence/1")[1])
        self.call("/api/briefs",{"question":"discovery"})
        self.call("/api/decisions",{"title":"Review","reviewer":"Demo","rationale":"Review first","status":"proposed","evidence_ids":[1]})
        status,summary=self.call("/api/overview")
        self.assertEqual(status,200)
        self.assertEqual(summary["counts"]["evidence"],3)
        self.assertEqual(summary["counts"]["briefs"],1)
        self.assertEqual(summary["counts"]["decisions"],1)
        self.assertEqual(summary["decision_status"]["proposed"],1)
        self.assertEqual(len(summary["recent_records"]),2)

    def test_retrieval_fixture(self):
        self.call("/api/demo",{})
        fixtures=[("discovery",[1,2]),("buffering",[3]),("zzzz-no-match",[]),("the and of",[])]
        for question,expected in fixtures:
            with self.subTest(question=question):
                status,result=self.call("/api/search",{"question":question})
                self.assertEqual(status,200)
                self.assertEqual([hit["id"] for hit in result["results"]],expected)

    def test_concept_retrieval(self):
        self.call("/api/demo",{})
        self.assertEqual(self.call("/api/search",{"question":"findability"})[1]["results"],[])
        status,result=self.call("/api/search",{"question":"findability","retrieval_mode":"concept"})
        self.assertEqual(status,200)
        self.assertEqual([h["id"] for h in result["results"]],[1,2])
        self.assertEqual(result["results"][0]["matched_concepts"],["discovery"])
        self.assertEqual(self.call("/api/search",{"question":"findability","retrieval_mode":"bad"})[0],400)
        status,brief=self.call("/api/briefs",{"question":"findability","retrieval_mode":"concept"})
        self.assertEqual(status,200)
        self.assertEqual(brief["retrieval_mode"],"concept")
        self.assertEqual(brief["evidence"][0]["matched_concepts"],["discovery"])
        self.assertEqual(self.call("/api/search",{"question":"zzzz-no-match","retrieval_mode":"concept"})[1]["results"],[])

    def test_knowledge_graph(self):
        self.assertEqual(self.call("/api/graph",auth=False)[0],401)
        self.assertEqual(self.call("/api/graph")[1]["nodes"],[])
        self.call("/api/demo",{})
        _,brief=self.call("/api/briefs",{"question":"discovery"})
        _,decision=self.call("/api/decisions",{"title":"Review","reviewer":"Demo","rationale":"Review first","status":"proposed","evidence_ids":[1]})
        status,g=self.call("/api/graph")
        self.assertEqual(status,200)
        ids={n["id"] for n in g["nodes"]}
        edges={(e["source"],e["relation"],e["target"]) for e in g["edges"]}
        self.assertIn(("record:"+str(brief["id"]),"references","evidence:1"),edges)
        self.assertIn(("record:"+str(decision["id"]),"references","evidence:1"),edges)
        self.assertIn(("evidence:1","mentions_topic","topic:discovery"),edges)
        self.assertTrue(all(s in ids and t in ids for s,_,t in edges))
        self.assertEqual(len(ids),len(g["nodes"]))

    def test_workflow_and_review(self):
        self.assertEqual(self.call("/api/workflows",auth=False)[0],401)
        self.assertEqual(self.call("/api/workflow-reviews",{},auth=False)[0],401)
        self.call("/api/demo",{})
        with patch("app.model_draft",side_effect=AssertionError("No external calls")):
            status,packet=self.call("/api/workflows",{"question":"findability","retrieval_mode":"concept"})
        self.assertEqual(status,200)
        self.assertEqual(packet["status"],"awaiting_review")
        self.assertEqual(packet["evidence_ids"],[1,2])
        self.assertEqual([s["role"] for s in packet["stages"]],["retriever","synthesizer","critic","planner"])
        from hashlib import sha256
        source=self.call("/api/evidence/1")[1]["body"]
        self.assertEqual(packet["evidence"][0]["sha256"],sha256(source.encode()).hexdigest())
        self.assertIn(packet["evidence"][0]["excerpt"],source)
        review={"workflow_id":packet["id"],"reviewer":"Demo","outcome":"accepted_for_analysis","rationale":"Reviewed sources"}
        status,result=self.call("/api/workflow-reviews",review)
        self.assertEqual(status,200)
        self.assertEqual(result["evidence_ids"],[1,2])
        self.assertEqual(self.call("/api/workflow-reviews",review)[0],400)
        runs=self.call("/api/workflows")[1]["workflows"]
        self.assertEqual(runs[0]["review"]["outcome"],"accepted_for_analysis")
        counts=self.call("/api/overview")[1]["counts"]
        self.assertEqual((counts["workflows"],counts["reviews"],counts["decisions"]),(1,1,0))
        edges=self.call("/api/graph")[1]["edges"]
        self.assertIn({"source":"record:"+str(result["id"]),"relation":"reviews","target":"record:"+str(packet["id"])},edges)

    def test_workflow_blocked(self):
        status,packet=self.call("/api/workflows",{"question":"discovery"})
        self.assertEqual(status,200)
        self.assertEqual(packet["status"],"blocked_no_evidence")
        self.assertEqual(packet["evidence_ids"],[])
        review={"workflow_id":packet["id"],"reviewer":"Demo","outcome":"accepted_for_analysis","rationale":"No sources"}
        self.assertEqual(self.call("/api/workflow-reviews",review)[0],400)
        review["outcome"]="needs_revision"
        self.assertEqual(self.call("/api/workflow-reviews",review)[0],200)
        self.assertEqual(self.call("/api/workflows",{"question":"x","external":True})[0],400)
        review["workflow_id"]=999
        self.assertEqual(self.call("/api/workflow-reviews",review)[0],400)

    def test_roles_and_actor(self):
        self.assertEqual(self.call("/api/me",token=self.viewer)[1],{"name":"view-a","role":"viewer","workspace":"default"})
        self.assertEqual(self.call("/api/demo",{},token=self.viewer)[0],403)
        self.assertEqual(self.call("/api/state",token="invalid")[0],401)
        self.assertEqual(self.call("/api/search",{"question":"x"},token=self.viewer)[0],200)
        payload={"title":"Research","source":"synthetic://r","body":"Discovery note","shareable":True}
        self.assertEqual(self.call("/api/evidence",payload,token=self.researcher)[0],403)
        payload["shareable"]=False
        status,item=self.call("/api/evidence",payload,token=self.researcher)
        self.assertEqual(status,200)
        self.assertEqual(self.call("/api/briefs",{"question":"discovery","external":True},token=self.researcher)[0],403)
        decision={"title":"Review","reviewer":"Display","status":"proposed","rationale":"Review","evidence_ids":[item["id"]]}
        self.assertEqual(self.call("/api/decisions",decision,token=self.researcher)[0],403)
        status,result=self.call("/api/decisions",decision,token=self.reviewer)
        self.assertEqual(status,200)
        self.assertEqual(result["actor"],"review-a")
        actors=[event["actor"] for event in self.call("/api/state")[1]["audit"]]
        self.assertEqual(actors,["review-a","research-a"])

    def test_import_atomic_idempotent(self):
        item={"external_id":"a1","title":"Fictional","source":"synthetic://a1","body":"Discovery observation"}
        batch={"source_system":"research_export","items":[item]}
        self.assertEqual(self.call("/api/import",batch,token=self.viewer)[0],403)
        status,first=self.call("/api/import",batch,token=self.researcher)
        self.assertEqual(status,200)
        self.assertEqual(first["created"],1)
        status,again=self.call("/api/import",batch,token=self.researcher)
        self.assertEqual(status,200)
        self.assertEqual(again["created"],0)
        self.assertEqual(first["items"][0]["evidence_id"],again["items"][0]["evidence_id"])
        bad={"source_system":"research_export","items":[{**item,"external_id":"a2"},{**item,"body":"changed"}]}
        self.assertEqual(self.call("/api/import",bad,token=self.researcher)[0],400)
        state=self.call("/api/state")[1]
        self.assertEqual(len(state["evidence"]),1)
        self.assertEqual(state["evidence"][0]["shareable"],0)
        self.assertEqual(self.call("/api/import",{"source_system":"research_export","items":[{**item,"external_id":"a3","shareable":True}]})[0],400)

    def test_retrieval_evaluation(self):
        self.call("/api/demo",{})
        cases={"cases":[{"question":"findability","relevant_ids":[1,2]},
                        {"question":"zzzz-no-match","relevant_ids":[]}]}
        self.assertEqual(self.call("/api/evaluations",cases,token=self.viewer)[0],403)
        with patch("app.model_draft",side_effect=AssertionError("No external calls")):
            status,result=self.call("/api/evaluations",cases,token=self.researcher)
        self.assertEqual(status,200)
        lexical=result["modes"]["lexical"]["summary"]
        concept=result["modes"]["concept"]["summary"]
        self.assertEqual(lexical["recall_at_5"],0)
        self.assertEqual(concept["recall_at_5"],1)
        self.assertEqual(concept["precision_at_5"],0.4)
        self.assertEqual(concept["mrr_at_5"],1)
        self.assertEqual(concept["no_match_accuracy"],1)
        self.assertEqual(self.call("/api/evaluations",{"cases":[{"question":"x","relevant_ids":[999]}]})[0],400)
        self.assertEqual(self.call("/api/overview")[1]["counts"]["evaluations"],1)

    def test_service_metrics(self):
        self.assertEqual(self.call("/api/metrics",auth=False)[0],401)
        self.assertEqual(self.call("/api/metrics",token=self.viewer)[0],403)
        self.call("/api/demo",{})
        self.call("/api/evidence/1")
        self.call("/api/evidence/999")
        self.call("/api/private-unrecognized-value")
        status,result=self.call("/api/metrics")
        self.assertEqual(status,200)
        self.assertGreaterEqual(result["requests"],5)
        self.assertIn("/api/evidence/{id}",[r["route"] for r in result["series"]])
        self.assertNotIn("private-unrecognized-value",json.dumps(result))
        self.assertNotIn("view-a",json.dumps(result))
        self.assertTrue(all(r["mean_ms"]>=0 for r in result["series"]))

    def test_exchange_permissions_and_validation(self):
        self.call("/api/demo",{})
        payload={"source_system":"demo_origin","evidence_ids":[2,1],"confirm_export":True}
        capabilities=self.call("/api/capabilities",token=self.viewer)[1]
        self.assertFalse(capabilities["exchange"]["export_allowed"])
        self.assertEqual(self.call("/api/exchange/export",payload,token=self.viewer)[0],403)
        self.assertEqual(self.call("/api/exchange/export",{**payload,"confirm_export":False})[0],400)
        self.assertEqual(self.call("/api/exchange/export",{**payload,"evidence_ids":[999]})[0],400)
        status,bundle=self.call("/api/exchange/export",payload,token=self.researcher)
        self.assertEqual(status,200)
        self.assertEqual([i["external_id"] for i in bundle["items"]],["evidence:1","evidence:2"])
        self.assertNotIn("shareable",bundle["items"][0])
        self.assertEqual(self.call("/api/exchange/import",bundle,token=self.viewer)[0],403)
        tampered={**bundle,"items":[{**bundle["items"][0],"body":"changed"},bundle["items"][1]]}
        self.assertEqual(self.call("/api/exchange/import",tampered)[0],400)
        self.assertEqual(self.call("/api/exchange/import",{**bundle,"version":"9.0"})[0],400)
        self.assertEqual(self.call("/api/exchange/import",bundle,token=self.researcher)[1]["created"],2)
        self.assertEqual(self.call("/api/exchange/import",bundle,token=self.researcher)[1]["created"],0)
        self.assertEqual(self.call("/api/overview")[1]["counts"]["evidence"],5)

    def test_pilot_acceptance(self):
        self.call("/api/demo",{})
        plan={"title":"Synthetic sandbox","scope":"Demo only","mode":"concept","minimum_cases":2,
              "thresholds":{"precision_at_5":0.4,"recall_at_5":1,"no_match_accuracy":1}}
        self.assertEqual(self.call("/api/pilot-plans",plan,token=self.viewer)[0],403)
        status,p=self.call("/api/pilot-plans",plan,token=self.researcher)
        self.assertEqual(status,200)
        _,ev=self.call("/api/evaluations",{"cases":[{"question":"findability","relevant_ids":[1,2]},
                  {"question":"zzzz-no-match","relevant_ids":[]}]},token=self.researcher)
        assessment={"plan_id":p["id"],"evaluation_id":ev["id"],"checks":{"authorized_data":True,"security_review":True,"recovery_drill":True,"source_review":True},
                    "outcome":"recommend_sandbox","rationale":"Fictional criteria met","evidence_ids":[1],
                    "baseline_minutes":10,"observed_minutes":8,"measurement_method":"Manual synthetic tasks"}
        self.assertEqual(self.call("/api/pilot-assessments",assessment,token=self.researcher)[0],403)
        failed={**assessment,"checks":{**assessment["checks"],"security_review":False}}
        self.assertEqual(self.call("/api/pilot-assessments",failed,token=self.reviewer)[0],400)
        status,a=self.call("/api/pilot-assessments",assessment,token=self.reviewer)
        self.assertEqual(status,200)
        self.assertTrue(all(g["pass"] for g in a["gates"]))
        self.assertAlmostEqual(a["time_comparison"]["relative_reduction"],0.2)
        self.assertEqual(self.call("/api/pilot-assessments",assessment,token=self.reviewer)[0],400)
        counts=self.call("/api/overview")[1]["counts"]
        self.assertEqual((counts["pilot_plans"],counts["pilot_assessments"]),(1,1))

    def test_pilot_preregistration_and_separation(self):
        self.call("/api/demo",{})
        _,early=self.call("/api/evaluations",{"cases":[{"question":"discovery","relevant_ids":[1,2]}]})
        _,p=self.call("/api/pilot-plans",{"title":"Plan","scope":"Synthetic","mode":"concept","minimum_cases":2,
                    "thresholds":{"precision_at_5":0,"recall_at_5":0,"no_match_accuracy":0}})
        a={"plan_id":p["id"],"evaluation_id":early["id"]}
        self.assertEqual(self.call("/api/pilot-assessments",a,token=self.reviewer)[0],400)
        _,later=self.call("/api/evaluations",{"cases":[{"question":"discovery","relevant_ids":[1,2]}]})
        self.assertEqual(self.call("/api/pilot-assessments",{**a,"evaluation_id":later["id"]})[0],400)

    def test_grounded_claim_review(self):
        self.call("/api/demo",{})
        payload={"question":"findability","retrieval_mode":"concept"}
        self.assertEqual(self.call("/api/grounded-drafts",payload,token=self.viewer)[0],403)
        status,draft=self.call("/api/grounded-drafts",payload,token=self.researcher)
        self.assertEqual(status,200)
        self.assertEqual(draft["status"],"awaiting_review")
        self.assertEqual(len(draft["claims"]),2)
        self.assertTrue(all(c["quote_verified"] and c["semantic_support"]=="unreviewed" for c in draft["claims"]))
        judgments=[{"claim_id":1,"verdict":"supported"},{"claim_id":2,"verdict":"uncertain"}]
        review={"draft_id":draft["id"],"judgments":judgments,"rationale":"Synthetic review"}
        self.assertEqual(self.call("/api/claim-reviews",review,token=self.researcher)[0],403)
        self.assertEqual(self.call("/api/claim-reviews",{**review,"judgments":judgments[:1]},token=self.reviewer)[0],400)
        status,result=self.call("/api/claim-reviews",review,token=self.reviewer)
        self.assertEqual(status,200)
        self.assertEqual(result["status"],"needs_revision")
        self.assertEqual(result["supported_fraction"],0.5)
        self.assertEqual(self.call("/api/claim-reviews",review,token=self.reviewer)[0],400)
        counts=self.call("/api/overview")[1]["counts"]
        self.assertEqual((counts["grounded_drafts"],counts["claim_reviews"]),(1,1))

    def test_grounded_external_validation(self):
        self.call("/api/demo",{})
        payload={"question":"discovery","external":True,"consent":True}
        self.assertEqual(self.call("/api/grounded-drafts",payload,token=self.researcher)[0],403)
        self.assertEqual(self.call("/api/grounded-drafts",{**payload,"consent":False})[0],400)
        with patch("app.grounding.model_claims",side_effect=AssertionError("No eligible source")):
            status,result=self.call("/api/grounded-drafts",payload)
            self.assertEqual(status,200)
            self.assertEqual(result["status"],"abstained")
        _,item=self.call("/api/evidence",{"title":"Discovery approved","source":"synthetic://approved","body":"Discovery note.","shareable":True})
        with patch("app.grounding.model_claims",return_value={"claims":[{"claim":"Invalid","evidence_id":item["id"],"quote":"fabricated quote"}]}):
            self.assertEqual(self.call("/api/grounded-drafts",payload)[0],400)
        with patch("app.grounding.model_claims",return_value={"claims":[{"claim":"Review me","evidence_id":item["id"],"quote":"Discovery note."}]}) as provider:
            status,draft=self.call("/api/grounded-drafts",payload)
            self.assertEqual(status,200)
            self.assertEqual([s["id"] for s in provider.call_args.args[1]],[item["id"]])
            self.assertEqual(draft["claims"][0]["semantic_support"],"unreviewed")
        review={"draft_id":draft["id"],"judgments":[{"claim_id":1,"verdict":"supported"}],"rationale":"Test"}
        self.assertEqual(self.call("/api/claim-reviews",review)[0],400)
        self.assertEqual(self.call("/api/overview")[1]["counts"]["grounded_drafts"],2)

    def test_lifecycle_governance(self):
        _,item=self.call("/api/evidence",{"title":"Discovery","source":"synthetic://policy","body":"Discovery note","shareable":True})
        i=item["id"]
        policy={"evidence_id":i,"classification":"restricted","lifecycle":"active","retention_review_on":"2000-01-01",
                "preservation_hold":True,"shareable":False,"reason":"Fictional policy"}
        self.assertEqual(self.call("/api/lifecycle",token=self.viewer)[0],403)
        self.assertEqual(self.call("/api/lifecycle",policy,token=self.researcher)[0],403)
        self.assertEqual(self.call("/api/lifecycle",{**policy,"shareable":True})[0],400)
        self.assertEqual(self.call("/api/lifecycle",{**policy,"retention_review_on":"2026-02-30"})[0],400)
        status,event=self.call("/api/lifecycle",policy)
        self.assertEqual(status,200)
        self.assertTrue(event["previous"]["shareable"])
        self.assertFalse(event["current"]["shareable"])
        self.assertEqual(self.call("/api/search",{"question":"discovery"})[1]["results"][0]["id"],i)
        with patch("app.grounding.model_claims",side_effect=AssertionError("Restricted evidence")):
            self.assertEqual(self.call("/api/grounded-drafts",{"question":"discovery","external":True,"consent":True})[1]["status"],"abstained")
        export={"source_system":"demo_origin","evidence_ids":[i],"confirm_export":True}
        self.assertEqual(self.call("/api/exchange/export",export)[0],400)
        self.assertEqual(self.call("/api/lifecycle",{**policy,"lifecycle":"archived"})[0],200)
        self.assertEqual(self.call("/api/search",{"question":"discovery"})[1]["results"],[])
        self.assertEqual(self.call("/api/evidence/"+str(i),token=self.viewer)[1]["body"],"Discovery note")
        report=self.call("/api/lifecycle")[1]
        self.assertEqual((report["archived"],report["preservation_holds"],report["review_due"]),(1,1,1))
        self.assertEqual(self.call("/api/lifecycle",{**policy,"classification":"internal","preservation_hold":False,"shareable":True})[0],200)
        self.assertEqual(self.call("/api/exchange/export",export)[0],200)
        self.assertEqual(self.call("/api/overview")[1]["counts"]["lifecycle_events"],3)

    def test_hybrid_retrieval_and_evaluation(self):
        self.call("/api/demo",{})
        status,result=self.call("/api/search",{"question":"findability","retrieval_mode":"hybrid"})
        self.assertEqual(status,200)
        self.assertEqual([r["id"] for r in result["results"]],[1,2])
        self.assertEqual(result["results"][0]["ranking_explanation"]["bm25"],0)
        self.assertEqual(result["results"][0]["ranking_explanation"]["concept_boost"],0.75)
        self.assertEqual(self.call("/api/search",{"question":"zzzz-no-match","retrieval_mode":"hybrid"})[1]["results"],[])
        status,packet=self.call("/api/workflows",{"question":"findability","retrieval_mode":"hybrid"})
        self.assertEqual(status,200)
        self.assertEqual(packet["evidence"][0]["ranking_version"],"bm25-concept-v1")
        status,ev=self.call("/api/evaluations",{"cases":[{"question":"findability","relevant_ids":[1,2]},{"question":"zzzz-no-match","relevant_ids":[]}]})
        self.assertEqual(status,200)
        self.assertEqual(ev["modes"]["hybrid"]["summary"]["recall_at_5"],1)
        self.assertEqual(ev["modes"]["hybrid"]["summary"]["no_match_accuracy"],1)
        status,draft=self.call("/api/grounded-drafts",{"question":"findability","retrieval_mode":"hybrid"})
        self.assertEqual(status,200)
        self.assertEqual(len(draft["claims"]),2)

    def test_hybrid_eligible_corpus_only(self):
        _,eligible=self.call("/api/evidence",{"title":"Discovery","source":"synthetic://allowed","body":"Discovery note","shareable":True})
        with patch("app.grounding.model_claims",return_value={"claims":[]}) as provider:
            payload={"question":"discovery","retrieval_mode":"hybrid","external":True,"consent":True}
            self.assertEqual(self.call("/api/grounded-drafts",payload)[0],200)
            self.assertEqual([s["id"] for s in provider.call_args.args[1]],[eligible["id"]])
        self.call("/api/demo",{})
        policy={"evidence_id":eligible["id"],"classification":"internal","lifecycle":"archived","retention_review_on":None,"preservation_hold":False,"shareable":False,"reason":"Synthetic archival"}
        self.assertEqual(self.call("/api/lifecycle",policy)[0],200)
        found=self.call("/api/search",{"question":"discovery","retrieval_mode":"hybrid"})[1]["results"]
        self.assertNotIn(eligible["id"],[r["id"] for r in found])
        self.assertTrue(all(r["ranking_explanation"]["eligible_corpus_size"]==3 for r in found))
        with patch("app.grounding.model_claims",side_effect=AssertionError("No eligible source")):
            self.assertEqual(self.call("/api/grounded-drafts",payload)[1]["status"],"abstained")

    def test_registered_binary_experiment(self):
        self.call("/api/demo",{})
        plan={"title":"Fictional test","hypothesis":"Higher completion","metric":"Completion","unit":"Participant",
              "direction":"higher","control_n":1000,"treatment_n":1000,"alpha":0.05,"minimum_effect":0.005,"evidence_ids":[1]}
        self.assertEqual(self.call("/api/ab-plans",plan,token=self.viewer)[0],403)
        self.assertEqual(self.call("/api/ab-plans",{**plan,"alpha":True})[0],400)
        status,p=self.call("/api/ab-plans",plan,token=self.researcher)
        self.assertEqual(status,200)
        final={"plan_id":p["id"],"control_n":1000,"treatment_n":1000,"control_successes":300,"treatment_successes":350,
               "attestations":{"randomized":True,"independent_units":True,"fixed_horizon_no_peeking":True,"complete_outcomes":True},"evidence_ids":[2]}
        self.assertEqual(self.call("/api/ab-analyses",final,token=self.viewer)[0],403)
        self.assertEqual(self.call("/api/ab-analyses",{**final,"control_n":999})[0],400)
        self.assertEqual(self.call("/api/ab-analyses",{**final,"control_successes":1001})[0],400)
        self.assertEqual(self.call("/api/ab-analyses",{**final,"plan_id":999})[0],400)
        status,a=self.call("/api/ab-analyses",final,token=self.researcher)
        self.assertEqual(status,200)
        self.assertAlmostEqual(a["statistics"]["absolute_difference"],0.05)
        self.assertAlmostEqual(a["statistics"]["p_value"],0.017,delta=0.002)
        self.assertEqual(a["statistical_signal"],"difference_detected")
        self.assertTrue(a["practical_threshold_supported"])
        self.assertEqual(a["status"],"awaiting_human_interpretation")
        self.assertEqual(self.call("/api/ab-analyses",final)[0],400)
        self.assertIn({"source":"record:"+str(a["id"]),"relation":"analyzes","target":"record:"+str(p["id"])},self.call("/api/graph")[1]["edges"])
        counts=self.call("/api/overview")[1]["counts"]
        self.assertEqual((counts["ab_plans"],counts["ab_analyses"]),(1,1))

    def test_binary_analysis_unattested_design(self):
        self.call("/api/demo",{})
        _,p=self.call("/api/ab-plans",{"title":"Test","hypothesis":"Lower rate","metric":"Errors","unit":"Participant",
            "direction":"lower","control_n":10,"treatment_n":10,"alpha":0.05,"minimum_effect":0.05,"evidence_ids":[1]})
        status,a=self.call("/api/ab-analyses",{"plan_id":p["id"],"control_n":10,"treatment_n":10,"control_successes":1,"treatment_successes":0,
            "attestations":{"randomized":False,"independent_units":True,"fixed_horizon_no_peeking":True,"complete_outcomes":True},"evidence_ids":[2]})
        self.assertEqual(status,200)
        self.assertIsNone(a["statistics"]["p_value"])
        self.assertIsNone(a["statistics"]["difference_interval"])
        self.assertIsNone(a["practical_threshold_supported"])
        self.assertEqual(a["statistical_signal"],"inference_unavailable")

    def test_strategy_portfolio(self):
        self.call("/api/demo",{})
        objective={"title":"Fictional discovery","description":"Improve discovery","metric":"Completion","unit":"fraction",
                   "direction":"higher","baseline":0.3,"target":0.4,"baseline_on":"2000-01-01","target_on":"2099-01-01","evidence_ids":[1]}
        self.assertEqual(self.call("/api/strategic-objectives",objective,token=self.viewer)[0],403)
        self.assertEqual(self.call("/api/strategic-objectives",{**objective,"target":0.2})[0],400)
        status,o=self.call("/api/strategic-objectives",objective,token=self.researcher)
        self.assertEqual(status,200)
        obs={"objective_id":o["id"],"observed_on":"2000-01-03","value":0.35,"method":"Fictional aggregate","evidence_ids":[2]}
        self.assertEqual(self.call("/api/kpi-observations",obs,token=self.researcher)[0],200)
        self.assertEqual(self.call("/api/kpi-observations",obs)[0],400)
        self.assertEqual(self.call("/api/kpi-observations",{**obs,"observed_on":"2000-01-02","value":0.31})[0],200)
        self.assertEqual(self.call("/api/kpi-observations",{**obs,"observed_on":"2099-01-01"})[0],400)
        _,brief=self.call("/api/briefs",{"question":"discovery"})
        initiative={"objective_id":o["id"],"title":"Filters","hypothesis":"Improve discovery",
                    "ratings":{"alignment":5,"impact":4,"evidence_strength":3,"feasibility":4},
                    "rationale":"Synthetic rubric","record_ids":[brief["id"]],"evidence_ids":[1]}
        self.assertEqual(self.call("/api/strategic-initiatives",{**initiative,"record_ids":[999]})[0],400)
        status,i=self.call("/api/strategic-initiatives",initiative,token=self.researcher)
        self.assertEqual(status,200)
        self.assertEqual(i["score"],81)
        review={"initiative_id":i["id"],"outcome":"prioritize_for_research","rationale":"Synthetic review"}
        self.assertEqual(self.call("/api/initiative-reviews",review,token=self.researcher)[0],403)
        self.assertEqual(self.call("/api/initiative-reviews",review,token=self.reviewer)[0],200)
        self.assertEqual(self.call("/api/initiative-reviews",review,token=self.reviewer)[0],400)
        _,p=self.call("/api/portfolio",token=self.viewer)
        self.assertEqual(p["counts"]["reviewed"],1)
        self.assertAlmostEqual(p["objectives"][0]["latest_observation"]["progress_fraction"],0.5)
        self.assertEqual(p["objectives"][0]["target_status"],"in_progress")
        self.assertEqual(p["initiatives"][0]["review"]["outcome"],"prioritize_for_research")
        self.assertIn({"source":"record:"+str(i["id"]),"relation":"aligns_to","target":"record:"+str(o["id"])},self.call("/api/graph")[1]["edges"])
        counts=self.call("/api/overview")[1]["counts"]
        self.assertEqual((counts["strategic_objectives"],counts["kpi_observations"],counts["strategic_initiatives"],counts["initiative_reviews"]),(1,2,1,1))

    def test_strategy_distinct_reviewer_and_lower_target(self):
        self.call("/api/demo",{})
        _,o=self.call("/api/strategic-objectives",{"title":"Errors","description":"Reduce errors","metric":"Errors","unit":"fraction",
            "direction":"lower","baseline":0.1,"target":0.05,"baseline_on":"2000-01-01","target_on":"2000-01-02","evidence_ids":[1]})
        _,obs=self.call("/api/kpi-observations",{"objective_id":o["id"],"observed_on":"2000-01-03","value":0.04,"method":"Synthetic","evidence_ids":[2]})
        self.assertTrue(obs["target_met"])
        self.assertGreater(obs["progress_fraction"],1)
        _,b=self.call("/api/briefs",{"question":"discovery"})
        _,i=self.call("/api/strategic-initiatives",{"objective_id":o["id"],"title":"Research","hypothesis":"Explore",
            "ratings":{"alignment":1,"impact":1,"evidence_strength":1,"feasibility":1},"rationale":"Synthetic","record_ids":[b["id"]],"evidence_ids":[1]})
        self.assertEqual(self.call("/api/initiative-reviews",{"initiative_id":i["id"],"outcome":"defer","rationale":"Review"})[0],400)
        self.assertEqual(self.call("/api/portfolio")[1]["objectives"][0]["target_status"],"target_met")

    def test_external_eligible_only(self):
        self.call("/api/demo",{})
        _,item=self.call("/api/evidence",{"title":"Discovery shareable","source":"synthetic://approved","body":"Discovery note.","shareable":True})
        with patch("app.model_draft",return_value="Draft") as model:
            status,result=self.call("/api/briefs",{"question":"findability","retrieval_mode":"concept","external":True,"consent":True})
            self.assertEqual(status,200)
            self.assertEqual([h["id"] for h in result["evidence"]],[item["id"]])
            self.assertEqual([h["id"] for h in model.call_args.args[1]],[item["id"]])

if __name__=="__main__":
    unittest.main()
