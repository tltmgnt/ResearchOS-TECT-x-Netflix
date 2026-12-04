import io
import json
import os
import unittest
from email.message import Message
from unittest.mock import patch
import security_controls as sc
import model_gateway

class InputControlsTest(unittest.TestCase):
    def test_strict_json(self):
        self.assertEqual(sc.strict_json(b'{"x":[1,true,null]}'),{"x":[1,True,None]})
        for raw in (b'{"x":1,"x":2}',b'{"x":{"a":1,"a":2}}',b'{"x":1e999}',
                    b'{"x":NaN}',b'{"x":"\\ud800"}',b'\xff',b'{"x":'+b'9'*65+b'}',
                    b'['*40+b'0'+b']'*40):
            with self.subTest(raw=raw),self.assertRaises(ValueError):
                sc.strict_json(raw)
    def test_framing(self):
        for header,value in (("Transfer-Encoding","chunked"),("Content-Encoding","gzip"),("Expect","100-continue")):
            h=Message()
            h[header]=value
            self.assertIn(sc.framing(h,"GET",100)[0],(400,417))
        h=Message()
        h["Content-Length"]="10"
        h["Content-Type"]="application/json"
        self.assertEqual(sc.framing(h,"POST",100),(None,None,10))
        self.assertEqual(sc.framing(h,"GET",100)[0],400)
        h["Content-Length"]="10"
        self.assertEqual(sc.framing(h,"POST",100)[0],400)
    def test_budget_isolation_and_refill(self):
        now=[0]
        budget=sc.PrincipalBudget([("a","admin"),("b","admin")],burst=2,per_minute=60,clock=lambda:now[0])
        self.assertTrue(budget.consume(("a","admin")))
        self.assertTrue(budget.consume(("a","admin")))
        self.assertFalse(budget.consume(("a","admin")))
        self.assertTrue(budget.consume(("b","admin")))
        self.assertFalse(budget.consume(("unknown","admin")))
        now[0]=1
        self.assertTrue(budget.consume(("a","admin")))
        self.assertFalse(budget.consume(("a","admin")))

class ModelTransportTest(unittest.TestCase):
    @patch.dict(os.environ,{"RESEARCHOS_ENABLE_MODEL":"1","OPENAI_API_KEY":"fictional","OPENAI_MODEL":"fictional"})
    def test_fixed_transport_and_bounded_response(self):
        class Response(io.BytesIO):
            status=200
        with patch("model_gateway.urllib.request.build_opener") as build:
            opener=build.return_value
            opener.open.return_value=Response(b'{"choices":[{"message":{"content":"fictional"}}]}')
            self.assertEqual(model_gateway.complete([]),"fictional")
            req=opener.open.call_args.args[0]
            self.assertEqual(req.full_url,model_gateway.ENDPOINT)
            self.assertEqual(build.call_args.args[0].proxies,{})
            self.assertIsNone(build.call_args.args[1].redirect_request(None,None,302,None,None,"https://example.com"))
            opener.open.return_value=Response(b'x'*(model_gateway.MAX_RESPONSE+1))
            with self.assertRaises(ValueError):
                model_gateway.complete([])
            opener.open.return_value=Response(b'{"choices":[{"message":{"content":"x","content":"y"}}]}')
            with self.assertRaises(ValueError):
                model_gateway.complete([])
