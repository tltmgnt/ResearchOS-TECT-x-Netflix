import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import ThreadingHTTPServer
import urllib.request
import urllib.error
from contextlib import closing
import app
from workspaces import registry

class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.a=Path(self.tmp.name)/"a.db"
        self.b=Path(self.tmp.name)/"b.db"
        self.ta="a"*32
        self.tb="b"*32
        self.tv="v"*32
        self.spec={"name":"studio_b","db":str(self.b),"admin_token":self.tb,
                   "principals":[{"name":"reader","role":"viewer","token":self.tv}]}
        self.config=json.dumps([self.spec])
        self.server=ThreadingHTTPServer(("127.0.0.1",0),app.handler(self.a,self.ta,"",self.config))
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
        self.thread.start()
        self.base="http://127.0.0.1:"+str(self.server.server_port)
    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.tmp.cleanup()
    def call(self,route,token,data=None,extra=None):
        headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"}
        headers.update(extra or {})
        req=urllib.request.Request(self.base+route,data=None if data is None else json.dumps(data).encode(),headers=headers)
        try:
            with urllib.request.urlopen(req,timeout=5) as r:
                return r.status,json.load(r)
        except urllib.error.HTTPError as r:
            with r:
                return r.code,json.load(r)
    def test_workspace_isolation(self):
        for token,title in ((self.ta,"Alpha confidential research"),(self.tb,"Beta playback research")):
            status,item=self.call("/api/evidence",token,{"title":title,"source":"synthetic://note","body":title})
            self.assertEqual((status,item["id"]),(200,1))
        self.assertEqual(self.call("/api/me",self.ta)[1]["workspace"],"default")
        self.assertEqual(self.call("/api/me",self.tv)[1]["workspace"],"studio_b")
        self.assertEqual(self.call("/api/evidence/1",self.tv,extra={"X-Workspace":"default"})[1]["title"],"Beta playback research")
        self.assertEqual(self.call("/api/search",self.tv,{"question":"Alpha"})[1]["results"],[])
        for route in ("/api/state","/api/overview","/api/graph","/api/workflows"):
            self.assertNotIn("Alpha",json.dumps(self.call(route,self.tv)[1]))
        self.assertEqual(self.call("/api/demo",self.tv,{})[0],403)
        self.assertEqual(self.call("/api/evidence/1","x"*32)[0],401)
        self.assertEqual(self.call("/api/overview",self.ta)[1]["counts"]["evidence"],1)
        self.assertEqual(self.call("/api/metrics",self.tv)[0],403)
        # A never used /api/search, so its metrics cannot contain B's search.
        self.assertNotIn("/api/search",[r["route"] for r in self.call("/api/metrics",self.ta)[1]["series"]])
        self.assertIn("/api/search",[r["route"] for r in self.call("/api/metrics",self.tb)[1]["series"]])
        bundle=self.call("/api/exchange/export",self.ta,{"source_system":"alpha","evidence_ids":[1],"confirm_export":True})[1]
        self.assertEqual(bundle["items"][0]["title"],"Alpha confidential research")
        self.assertEqual(self.call("/api/exchange/import",self.tb,bundle)[1]["created"],1)
        self.assertEqual(self.call("/api/overview",self.tb)[1]["counts"]["evidence"],2)
        self.assertEqual(self.call("/api/overview",self.ta)[1]["counts"]["evidence"],1)
    def test_registry_rejects_aliases_and_duplicate_credentials(self):
        for spec in ({**self.spec,"admin_token":self.ta},{**self.spec,"db":str(self.a)},
                     {**self.spec,"name":"default"},{**self.spec,"principals":[{"name":"reader","role":"viewer","token":self.ta}]}):
            with self.subTest(spec=spec["name"]),self.assertRaises(ValueError):
                registry(self.a,self.ta,"",json.dumps([spec]))
        alias=Path(self.tmp.name)/"alias.db"
        os.link(self.a,alias)
        with self.assertRaises(ValueError):
            registry(self.a,self.ta,"",json.dumps([{**self.spec,"db":str(alias)}]))
        with self.assertRaises(ValueError):
            app.handler(self.b,self.ta)
