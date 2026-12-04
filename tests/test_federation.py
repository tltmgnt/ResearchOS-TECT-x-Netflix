import io
import json
import tempfile
import threading
import time
import unittest
import urllib.request
import urllib.error
from pathlib import Path
from http.server import ThreadingHTTPServer
from unittest.mock import patch
import app
import federation
from workspaces import registry

def config():
    return {"issuer":"https://id.example.invalid","introspection_url":"https://id.example.invalid/introspect",
        "audience":"researchos-api","client_id":"resource-client","client_secret":"fictional-secret",
        "authorized_client_id":"approved-app","mappings":[{"subject":"subject-1","workspace":"default",
            "name":"fed-analyst","role":"researcher","routes":["GET /api/me","GET /api/capabilities","GET /api/evidence/{id}","POST /api/evidence"]}]}

def claims():
    return {"active":True,"iss":"https://id.example.invalid","aud":["researchos-api"],"client_id":"approved-app",
        "exp":int(time.time())+300,"scope":"researchos.access","token_type":"Bearer","sub":"subject-1","role":"admin","workspace":"other"}

class FederationTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"a.db"
        self.token="a"*32
        self.spaces=registry(self.path,self.token)
        self.f=federation.Federation(config(),self.spaces)
    def tearDown(self):
        self.tmp.cleanup()
    def test_claim_constraints(self):
        now=time.time()
        self.assertEqual(self.f.resolve_claims(claims(),now).principal.role,"researcher")
        for field,value in (("active",1),("iss","https://wrong.invalid"),("aud","other"),("client_id","wrong"),
            ("exp",int(now)-1),("exp",True),("nbf",int(now)+100),("scope","other"),("token_type","ID"),("sub","unknown")):
            with self.subTest(field=field):
                self.assertIsNone(self.f.resolve_claims({**claims(),field:value},now))
    def test_configuration_rejects_privilege_and_endpoint(self):
        for field,value in (("role","admin"),("workspace","other"),("routes",["POST /api/decisions"]),("name","local-admin")):
            c=config()
            c["mappings"][0][field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):
                federation.Federation(c,self.spaces)
        for url in ("http://id.example.invalid","https://user:pass@id.example.invalid","https://id.example.invalid/x?secret=1"):
            with self.assertRaises(ValueError):
                federation.Federation({**config(),"introspection_url":url},self.spaces)
    def test_transport(self):
        class Response(io.BytesIO):
            status=200
        with patch("federation.urllib.request.build_opener") as build:
            opener=build.return_value
            opener.open.return_value=Response(json.dumps(claims()).encode())
            self.assertTrue(self.f.introspect("opaque-token")["active"])
            req=opener.open.call_args.args[0]
            self.assertEqual(req.full_url,config()["introspection_url"])
            self.assertEqual(build.call_args.args[0].proxies,{})
            self.assertIsNone(build.call_args.args[1].redirect_request(None,None,302,None,None,"https://other.invalid"))
            opener.open.return_value=Response(b"x"*(federation.MAX_RESPONSE+1))
            with self.assertRaises(federation.Unavailable):
                self.f.introspect("opaque-token")
    def test_http_scope_and_no_fallback(self):
        server=ThreadingHTTPServer(("127.0.0.1",0),app.handler(self.path,self.token,federation_json=json.dumps(config())))
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        base="http://127.0.0.1:"+str(server.server_port)
        def call(route,token="opaque-token",mode="federated",data=None):
            headers={"Authorization":"Bearer "+token,"X-ResearchOS-Auth":mode,"Content-Type":"application/json"}
            req=urllib.request.Request(base+route,headers=headers,data=None if data is None else json.dumps(data).encode())
            try:
                with urllib.request.urlopen(req,timeout=5) as r:
                    return r.status,json.load(r)
            except urllib.error.HTTPError as r:
                with r:
                    return r.code,json.load(r)
        try:
            with patch.object(federation.Federation,"introspect",return_value=claims()) as provider:
                self.assertEqual(call("/api/me",token=self.token)[0],401)
                self.assertEqual(call("/api/me",mode="local")[0],401)
                provider.assert_not_called()
                self.assertEqual(call("/api/me")[1]["name"],"fed-analyst")
                self.assertEqual(call("/api/state")[0],403)
                self.assertEqual(call("/api/evidence",data={"title":"Fictional","source":"synthetic://1","body":"Note","shareable":True})[0],403)
                self.assertEqual(call("/api/evidence",data={"title":"Fictional","source":"synthetic://1","body":"Note"})[0],200)
                self.assertEqual(call("/api/evidence/1")[1]["title"],"Fictional")
                self.assertEqual(call("/api/state",token=self.token,mode="local")[1]["audit"][0]["actor"],"fed-analyst")
            with patch.object(federation.Federation,"introspect",return_value={"active":False}):
                self.assertEqual(call("/api/me")[0],401)
            with patch.object(federation.Federation,"introspect",side_effect=federation.Unavailable()):
                self.assertEqual(call("/api/me")[0],503)
                self.assertEqual(call("/api/me",token=self.token,mode="local")[0],200)
        finally:
            server.shutdown()
            server.server_close()
            thread.join()
