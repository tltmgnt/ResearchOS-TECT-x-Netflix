import json
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
import app
from exchange import digest, export_bundle

class ExchangeTest(unittest.TestCase):
    def test_cross_workspace_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            a=Path(directory)/"a.db"
            b=Path(directory)/"b.db"
            app.init(a)
            app.init(b)
            with closing(app.connect(a)) as db,db:
                item=app.evidence(db,{"title":"Fictional café","source":"synthetic://a","body":"Discovery 🎬 note","shareable":True})
            with closing(app.connect(a)) as db,db:
                bundle=app.dispatch(db,"/api/exchange/export",{"source_system":"workspace_a","evidence_ids":[item["id"]],"confirm_export":True})
            with closing(app.connect(b)) as db,db:
                result=app.dispatch(db,"/api/exchange/import",json.loads(json.dumps(bundle,ensure_ascii=False)))
                self.assertEqual(result["created"],1)
                row=db.execute("SELECT * FROM evidence").fetchone()
                self.assertEqual(row["body"],"Discovery 🎬 note")
                self.assertEqual(row["shareable"],0)
            with closing(app.connect(b)) as db,db:
                self.assertEqual(app.dispatch(db,"/api/exchange/import",bundle)["created"],0)
            with closing(app.connect(a)) as db:
                with self.assertRaises(ValueError):
                    export_bundle(db,{"source_system":"workspace_a","evidence_ids":[1],"confirm_export":True},10)

    def test_canonical_order(self):
        self.assertEqual(digest({"z":"é","a":1}),digest({"a":1,"z":"é"}))
