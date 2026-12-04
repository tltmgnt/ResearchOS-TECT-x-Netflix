import http.client
import json
import unittest
from unittest.mock import patch
import test_app
from security_controls import PrincipalBudget

class SecurityHTTPTest(unittest.TestCase):
    def setUp(self):
        self.case=test_app.HTTPTest(methodName="test_end_to_end")
        self.case.setUp()
    def tearDown(self):
        self.case.tearDown()
    def raw(self,body,extra=()):
        conn=http.client.HTTPConnection("127.0.0.1",self.case.server.server_port,timeout=5)
        try:
            conn.putrequest("POST","/api/evidence")
            conn.putheader("Authorization","Bearer "+self.case.token)
            conn.putheader("Content-Type","application/json")
            conn.putheader("Content-Length",str(len(body)))
            for name,value in extra:
                conn.putheader(name,value)
            conn.endheaders(body)
            with conn.getresponse() as response:
                return response.status,json.loads(response.read()),dict(response.getheaders())
        finally:
            conn.close()
    def test_adversarial_input_no_mutation(self):
        for body,headers in (
            (b'{"title":"x","title":"y","source":"synthetic","body":"x"}',()),
            (b'{"title":"x","source":"synthetic","body":"\\ud800"}',()),
            (b'{}',(("Authorization","Bearer "+self.case.token),)),
            (b'{}',(("Content-Length","2"),)),
            (b'{}',(("Transfer-Encoding","chunked"),)),
        ):
            with self.subTest(body=body,headers=headers):
                status,_,headers=self.raw(body,headers)
                self.assertEqual(status,400)
                self.assertEqual(headers["Connection"],"close")
                self.assertEqual(headers["X-Frame-Options"],"DENY")
        self.assertEqual(self.case.call("/api/overview")[1]["counts"]["evidence"],0)
        self.assertEqual(self.case.call("/api/evidence",{"title":"valid","source":"synthetic","body":"valid"})[0],200)
    def test_role_matrix_for_sensitive_actions(self):
        for token in (self.case.viewer,self.case.researcher,self.case.reviewer):
            for path in ("/api/search-index","/api/lifecycle","/api/metrics"):
                self.assertEqual(self.case.call(path,token=token)[0],403)
            self.assertEqual(self.case.call("/api/search-index",{"confirm_rebuild":True},token=token)[0],403)
            self.assertEqual(self.case.call("/api/grounded-drafts",{"question":"x","external":True,"consent":True},token=token)[0],403)
    def test_http_budget_exhaustion(self):
        # Force a deterministic exhausted budget without a live load test.
        with patch.object(PrincipalBudget,"consume",return_value=False):
            self.assertEqual(self.case.call("/api/me")[0],429)
        self.assertEqual(self.case.call("/api/me")[0],200)
