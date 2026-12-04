import unittest
from grounding import check_claims

class GroundingTest(unittest.TestCase):
    def test_quote_and_reference_rejection(self):
        sources=[{"id":1,"body":"Observed a change. No causal inference."}]
        for item in (
            {"claim":"A claim","evidence_id":2,"quote":"Observed a change."},
            {"claim":"A claim","evidence_id":True,"quote":"Observed a change."},
            {"claim":"A claim","evidence_id":1,"quote":"Proven causal effect."},
            {"claim":"A claim","evidence_id":1,"quote":" "},
        ):
            with self.subTest(item=item),self.assertRaises(ValueError):
                check_claims({"claims":[item]},sources)
    def test_quote_not_semantic_proof(self):
        claims=check_claims({"claims":[{"claim":"Causality proven","evidence_id":1,"quote":"No causal inference."}]},
                           [{"id":1,"body":"No causal inference."}])
        self.assertTrue(claims[0]["quote_verified"])
        self.assertEqual(claims[0]["semantic_support"],"unreviewed")
