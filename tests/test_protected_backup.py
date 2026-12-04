import os
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
import app
import protected_backup as pb
from operations import verify

class ProtectedBackupTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.stage=self.root/"stage"
        self.stage.mkdir(mode=0o700)
        self.key=self.root/"one.key"
        self.new=self.root/"two.key"
        pb.generate_key(self.key)
        pb.generate_key(self.new)
        self.db=self.root/"source.db"
        app.init(self.db)
        with closing(app.connect(self.db)) as db,db:
            app.evidence(db,{"title":"Fictional","source":"synthetic://private","body":"unique-secret-fixture-123"})
        self.enc=self.root/"snapshot.rosenc"
    def tearDown(self):
        self.tmp.cleanup()
    def test_roundtrip_rotation_and_no_overwrite(self):
        counts=pb.backup(self.db,self.enc,self.key,self.stage)
        self.assertEqual(counts["evidence"],1)
        self.assertNotIn(b"unique-secret-fixture-123",self.enc.read_bytes())
        self.assertEqual(pb.verified_plain(self.enc,self.key,self.stage),counts)
        restored=self.root/"restored.db"
        self.assertEqual(pb.verified_plain(self.enc,self.key,self.stage,restored),verify(restored))
        with closing(app.connect(restored)) as db:
            self.assertEqual(db.execute("SELECT body FROM evidence").fetchone()[0],"unique-secret-fixture-123")
        rotated=self.root/"rotated.rosenc"
        pb.rotate(self.enc,rotated,self.key,self.new)
        self.assertEqual(pb.verified_plain(rotated,self.new,self.stage),counts)
        with self.assertRaises(ValueError):
            pb.verified_plain(rotated,self.key,self.stage)
        with self.assertRaises(FileExistsError):
            pb.backup(self.db,self.enc,self.key,self.stage)
        with self.assertRaises(FileExistsError):
            pb.verified_plain(self.enc,self.key,self.stage,restored)
        with self.assertRaises(FileExistsError):
            pb.generate_key(self.key)
        self.assertEqual(list(self.stage.iterdir()),[])
    def test_tampering_and_wrong_key(self):
        pb.backup(self.db,self.enc,self.key,self.stage)
        original=self.enc.read_bytes()
        for offset in (0,pb.HEADER_SIZE-1,pb.HEADER_SIZE,len(original)-1):
            damaged=bytearray(original)
            damaged[offset]^=1
            bad=self.root/"bad.rosenc"
            bad.write_bytes(damaged)
            target=self.root/"failed.db"
            with self.assertRaises(ValueError):
                pb.verified_plain(bad,self.key,self.stage,target)
            self.assertFalse(target.exists())
        with self.assertRaises(ValueError):
            pb.verified_plain(self.enc,self.new,self.stage)
        self.assertEqual(list(self.stage.iterdir()),[])
    def test_permissions_and_key_validation(self):
        self.key.chmod(0o644)
        with self.assertRaises(ValueError):
            pb.load_key(self.key)
        self.key.chmod(0o600)
        alias=self.root/"alias.key"
        alias.symlink_to(self.key)
        with self.assertRaises(OSError):
            pb.load_key(alias)
        self.stage.chmod(0o755)
        with self.assertRaises(ValueError):
            pb.backup(self.db,self.enc,self.key,self.stage)
        self.assertFalse(self.enc.exists())
        self.assertEqual(stat_mode(self.new),0o600)
    def test_authenticated_non_database_rejected(self):
        self.enc.write_bytes(pb.seal(b"not SQLite",pb.load_key(self.key)))
        target=self.root/"failed.db"
        with self.assertRaises(Exception):
            pb.verified_plain(self.enc,self.key,self.stage,target)
        self.assertFalse(target.exists())
        self.assertEqual(list(self.stage.iterdir()),[])
    def test_random_nonce_and_truncation(self):
        key=pb.load_key(self.key)
        a,b=pb.seal(b"sample",key),pb.seal(b"sample",key)
        self.assertNotEqual(a,b)
        self.assertEqual(pb.unseal(a,key),b"sample")
        with self.assertRaises(ValueError):
            pb.unseal(a[:-1],key)
        with self.assertRaises(ValueError):
            pb.rotate(self.enc,self.root/"same.rosenc",self.key,self.key)

def stat_mode(path):
    return os.stat(path).st_mode&0o777
