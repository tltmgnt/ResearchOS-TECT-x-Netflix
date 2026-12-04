import unittest
from ranking import rank,tokens
from app import STOP_WORDS

def row(i,title,body):
    return {"id":i,"title":title,"body":body}

class RankingTest(unittest.TestCase):
    def test_unicode_and_title_weight(self):
        rows=[row(1,"Other","CAFÉ menu"),row(2,"Café","Other menu"),row(3,"Playback","Buffering")]
        result=rank(rows,"Cafe\u0301",STOP_WORDS)
        self.assertEqual([r["id"] for r in result],[2,1])
        self.assertEqual(result[0]["ranking_explanation"]["matched_terms"],["café"])
        self.assertEqual(tokens("字幕",STOP_WORDS),["字幕"])
    def test_deterministic_ties_and_empty(self):
        rows=[row(8,"Discovery","Note"),row(3,"Discovery","Note")]
        self.assertEqual([r["id"] for r in rank(rows,"findability",STOP_WORDS)],[3,8])
        self.assertEqual(rank(rows,"the and",STOP_WORDS),[])
        self.assertEqual(rank([],"discovery",STOP_WORDS),[])
    def test_rare_term_weight(self):
        rows=[row(1,"Common","common"),row(2,"Common","rare"),row(3,"Common","common")]
        self.assertEqual(rank(rows,"common rare",STOP_WORDS)[0]["id"],2)
