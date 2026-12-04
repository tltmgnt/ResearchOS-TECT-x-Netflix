import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
import app
from operations import ready

class LifecycleMigrationTest(unittest.TestCase):
    def test_legacy_migration_preserves_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"legacy.db"
            with closing(sqlite3.connect(path)) as db,db:
                db.execute("CREATE TABLE evidence(id INTEGER PRIMARY KEY,title TEXT NOT NULL,source TEXT NOT NULL,body TEXT NOT NULL,shareable INTEGER NOT NULL DEFAULT 0,created TEXT NOT NULL)")
                db.execute("INSERT INTO evidence VALUES(1,'Title','synthetic://old','Body',1,'old')")
            app.init(path)
            app.init(path)
            self.assertTrue(ready(path))
            with closing(app.connect(path)) as db:
                row=db.execute("SELECT * FROM evidence WHERE id=1").fetchone()
                self.assertEqual((row["body"],row["classification"],row["lifecycle"],row["shareable"]),("Body","internal","active",1))
                self.assertIsNone(row["retention_review_on"])
                self.assertEqual(row["preservation_hold"],0)
