import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
import app
import audit_chain as chain
from operations import copy_verified,verify
import test_app

class AuditChainTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.path=self.root/"source.db"
        app.init(self.path)
    def tearDown(self):
        self.tmp.cleanup()
    def add(self,db,title):
        app.evidence(db,{"title":title,"source":"synthetic://audit","body":"Fictional note"})
    def test_append_rollback_and_trusted_prefix(self):
        with closing(app.connect(self.path)) as db:
            with db:
                self.add(db,"First")
            anchor=chain.inspect(db)["checkpoint"]
            try:
                with db:
                    self.add(db,"Rolled back")
                    raise RuntimeError("rollback")
            except RuntimeError:
                pass
            self.assertEqual(chain.inspect(db)["checkpoint"],anchor)
            with db:
                self.add(db,"Second")
            report=chain.inspect(db,anchor)
            self.assertTrue(report["external_checkpoint_checked"])
            self.assertEqual(report["checkpoint"]["event_count"],2)
        snapshot=self.root/"snapshot.db"
        copy_verified(self.path,snapshot)
        with closing(app.connect(snapshot)) as db:
            self.assertEqual(chain.inspect(db,anchor)["checkpoint"],report["checkpoint"])
    def test_tamper_and_missing_row_rejected(self):
        with closing(app.connect(self.path)) as db,db:
            self.add(db,"First")
            self.add(db,"Second")
        with closing(app.connect(self.path)) as db,db:
            db.execute("UPDATE audit SET actor='changed' WHERE id=1")
            with self.assertRaises(ValueError):
                chain.inspect(db)
        with self.assertRaises(ValueError):
            verify(self.path)
        with self.assertRaises(ValueError):
            copy_verified(self.path,self.root/"bad.db")
        self.assertFalse((self.root/"bad.db").exists())
        with self.assertRaises(ValueError):
            app.init(self.path)
    def test_truncation_and_external_anchor(self):
        with closing(app.connect(self.path)) as db,db:
            self.add(db,"First")
            self.add(db,"Second")
            anchor=chain.inspect(db)["checkpoint"]
            db.execute("DELETE FROM audit_chain WHERE audit_id=2")
            db.execute("DELETE FROM audit WHERE id=2")
            with self.assertRaises(ValueError):
                chain.inspect(db)
            # A writer who can rewrite all local chain metadata can hide truncation.
            tail=db.execute("SELECT digest FROM audit_chain WHERE audit_id=1").fetchone()[0]
            db.execute("UPDATE audit_chain_meta SET event_count=1,last_id=1,head=?",(tail,))
            self.assertEqual(chain.inspect(db)["status"],"verified")
            with self.assertRaises(ValueError):
                chain.inspect(db,anchor)
    def test_legacy_migration_and_no_silent_rebaseline(self):
        with closing(app.connect(self.path)) as db,db:
            db.execute("DROP TABLE audit_chain")
            db.execute("DROP TABLE audit_chain_meta")
            db.execute("DELETE FROM markers WHERE name=?",(chain.MARKER,))
            db.execute("INSERT INTO audit(action,target,created,actor) VALUES('legacy','1','old','legacy-unknown')")
        app.init(self.path)
        with closing(app.connect(self.path)) as db:
            checkpoint=chain.inspect(db)["checkpoint"]
            self.assertEqual(checkpoint["event_count"],1)
        app.init(self.path)
        with closing(app.connect(self.path)) as db,db:
            self.assertEqual(chain.inspect(db)["checkpoint"],checkpoint)
            db.execute("DROP TABLE audit_chain")
        with self.assertRaises(sqlite3.Error):
            app.init(self.path)
    def test_independent_chain_rejected(self):
        other=self.root/"other.db"
        app.init(other)
        with closing(app.connect(self.path)) as db,closing(app.connect(other)) as peer:
            with self.assertRaises(ValueError):
                chain.inspect(peer,chain.inspect(db)["checkpoint"])

class AuditHTTPTest(unittest.TestCase):
    def test_admin_verification_and_tamper_status(self):
        case=test_app.HTTPTest(methodName="test_end_to_end")
        case.setUp()
        try:
            case.call("/api/demo",{})
            self.assertEqual(case.call("/api/audit-integrity",token=case.viewer)[0],403)
            self.assertEqual(case.call("/api/audit-integrity",token=case.researcher)[0],403)
            status,report=case.call("/api/audit-integrity")
            self.assertEqual(status,200)
            self.assertEqual(report["checkpoint"]["event_count"],case.call("/api/overview")[1]["counts"]["audit_events"])
            with closing(app.connect(case.path)) as db,db:
                db.execute("UPDATE audit SET action='modified' WHERE id=1")
            self.assertEqual(case.call("/api/audit-integrity")[0],409)
        finally:
            case.tearDown()
