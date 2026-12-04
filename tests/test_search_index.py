import tempfile
import unittest
from contextlib import closing
from pathlib import Path
import app
import search_index

class IndexTest(unittest.TestCase):
    def test_exact_parity_and_policy(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"index.db"
            app.init(path)
            with closing(app.connect(path)) as db,db:
                app.dispatch(db,"/api/demo",{})
                app.evidence(db,{"title":"Café discovery","source":"synthetic://unicode","body":"CAFÉ subtitles discovery","shareable":True})
                app.evidence(db,{"title":"findability","source":"synthetic://private","body":"findability finding","shareable":False})
                db.execute("UPDATE evidence SET lifecycle='archived' WHERE id=1")
                for shareable in (False,True):
                    for mode in ("lexical","concept","hybrid"):
                        for q in ("findability","discovery","Cafe\u0301","accessibility","the and","no-match-zzzz"):
                            with self.subTest(mode=mode,q=q,shareable=shareable):
                                self.assertEqual(app.retrieve(db,q,shareable,mode),app.retrieve_scan(db,q,shareable,mode))
                self.assertEqual(search_index.status(db)["indexed_count"],5)
                before=app.retrieve(db,"discovery",mode="hybrid")
                search_index.rebuild(db,app.STOP_WORDS)
                self.assertEqual(app.retrieve(db,"discovery",mode="hybrid"),before)

    def test_migration_and_rollback(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"index.db"
            app.init(path)
            with closing(app.connect(path)) as db,db:
                app.dispatch(db,"/api/demo",{})
                db.execute("DROP TABLE search_postings")
                db.execute("DROP TABLE search_docs")
                db.execute("DELETE FROM markers WHERE name=?",(search_index.MARKER,))
            app.init(path)
            with closing(app.connect(path)) as db:
                self.assertEqual(search_index.status(db)["indexed_count"],3)
                self.assertEqual(app.retrieve(db,"findability",mode="concept"),app.retrieve_scan(db,"findability",mode="concept"))
                db.rollback()
                try:
                    with db:
                        app.evidence(db,{"title":"Unique rollback token","source":"synthetic://rollback","body":"rollback"})
                        raise ValueError("rollback")
                except ValueError:
                    pass
                self.assertEqual(app.retrieve(db,"rollback"),[])
                self.assertEqual(search_index.status(db)["indexed_count"],3)
