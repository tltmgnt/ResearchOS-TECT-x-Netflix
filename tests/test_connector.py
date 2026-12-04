import json
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import urllib.request
import urllib.error
import app
from connector_client import origin,push
from identity import credentials

class ConnectorTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"db.sqlite"
        app.init(self.path)
        self.admin="a"*32
        self.token="b"*32
        named=json.dumps([{"name":"source_a","role":"connector","token":self.token}])
        self.server=ThreadingHTTPServer(("127.0.0.1",0),app.handler(self.path,self.admin,named))
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        self.base="http://127.0.0.1:"+str(self.server.server_port)
        self.batch={"source_system":"source_a","items":[{"external_id":"a1","title":"Fictional","source":"synthetic://a1","body":"Discovery note"}]}
    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.tmp.cleanup()
    def call(self,route,data=None,token=None):
        request=urllib.request.Request(self.base+route,data=None if data is None else json.dumps(data).encode(),
            headers={"Authorization":"Bearer "+(token or self.token),"Content-Type":"application/json"})
        try:
            with urllib.request.urlopen(request,timeout=5) as response:
                return response.status,json.load(response)
        except urllib.error.HTTPError as response:
            with response:
                return response.code,json.load(response)
    def test_scoped_push_and_replay(self):
        with self.assertRaises(ValueError):
            push(self.base,self.token,self.batch)
        self.assertEqual(push(self.base,self.token,self.batch,confirm=True)["created"],1)
        self.assertEqual(push(self.base,self.token,self.batch,confirm=True)["created"],0)
        state=self.call("/api/state",token=self.admin)[1]
        self.assertEqual(len(state["evidence"]),1)
        self.assertEqual(state["evidence"][0]["shareable"],0)
        self.assertTrue(all(row["actor"]=="source_a" for row in state["audit"]))
    def test_scope_and_namespace(self):
        for route in ("/api/state","/api/evidence/1","/api/graph","/api/overview","/api/workflows","/api/metrics"):
            self.assertEqual(self.call(route)[0],403)
        for route in ("/api/search","/api/evidence","/api/exchange/export","/api/briefs","/api/demo","/api/decisions"):
            self.assertEqual(self.call(route,{})[0],403)
        self.assertEqual(self.call("/api/import",{**self.batch,"source_system":"other"})[0],403)
        self.assertEqual(self.call("/api/exchange/import",{"source_system":"other"})[0],403)
        self.assertEqual(self.call("/api/me")[1]["role"],"connector")
        with self.assertRaises(ValueError):
            push(self.base,self.admin,self.batch,confirm=True)
        with self.assertRaises(ValueError):
            credentials(self.admin,json.dumps([{"name":"Invalid.Namespace","role":"connector","token":self.token}]))
    def test_destination_policy(self):
        self.assertEqual(origin("http://127.0.0.1:8080/"),"http://127.0.0.1:8080")
        for url in ("http://example.com","https://user:pass@example.com","https://example.com/path","https://example.com?x=1","file:///tmp/test","http://localhost:8080"):
            with self.subTest(url=url),self.assertRaises(ValueError):
                origin(url)
    def test_redirect_not_followed(self):
        calls=[]
        class Redirect(BaseHTTPRequestHandler):
            def do_GET(self):
                calls.append(self.path)
                self.send_response(302)
                self.send_header("Location",self.server.redirect_target)
                self.end_headers()
            def log_message(self,*args):
                pass
        server=ThreadingHTTPServer(("127.0.0.1",0),Redirect)
        server.redirect_target="http://127.0.0.1:"+str(server.server_port)+"/second"
        thread=threading.Thread(target=server.serve_forever,daemon=True)
        thread.start()
        try:
            with self.assertRaises(ValueError):
                push("http://127.0.0.1:"+str(server.server_port),self.token,self.batch,confirm=True)
            self.assertEqual(calls,["/api/capabilities"])
        finally:
            server.shutdown()
            server.server_close()
            thread.join()
