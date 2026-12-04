import json
import unittest
from identity import credentials, authenticate

class IdentityTest(unittest.TestCase):
    def test_duplicate_token_rejected(self):
        token="a"*32
        with self.assertRaises(ValueError):
            credentials(token,json.dumps([{"name":"someone","role":"viewer","token":token}]))
    def test_bad_role_rejected(self):
        with self.assertRaises(ValueError):
            credentials("a"*32,json.dumps([{"name":"someone","role":"unknown","token":"b"*32}]))
    def test_exact_bearer(self):
        entries=credentials("a"*32)
        self.assertIsNone(authenticate("bearer "+"a"*32,entries))
        self.assertEqual(authenticate("Bearer "+"a"*32,entries).role,"admin")
