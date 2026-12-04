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
        self.server=ThreadingHTTPServer(("127.0.0.1",0),app.handler(self.path,self.token))
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        self.base="http://127.0.0.1:"+str(self.server.server_port)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.tmp.cleanup()

    def call(self,path,data=None,auth=True):
        headers={"Content-Type":"application/json"}
        if auth:
            headers["Authorization"]="Bearer "+self.token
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
