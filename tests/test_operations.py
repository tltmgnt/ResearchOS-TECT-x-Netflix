import socket
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path
import urllib.request
import app
from operations import copy_verified, ready, verify
from runtime import BoundedServer

class OperationsTest(unittest.TestCase):
    def test_backup_restore(self):
        with tempfile.TemporaryDirectory() as directory:
            src=Path(directory)/"source.db"
            backup=Path(directory)/"backup.db"
            restored=Path(directory)/"restored.db"
            self.assertFalse(ready(src))
            self.assertFalse(src.exists())
            app.init(src)
            self.assertTrue(ready(src))
            with closing(app.connect(src)) as db,db:
                app.dispatch(db,"/api/demo",{})
                app.dispatch(db,"/api/workflows",{"question":"discovery"})
            counts=copy_verified(src,backup)
            self.assertEqual(counts["evidence"],3)
            self.assertEqual(counts["records"],1)
            with self.assertRaises(FileExistsError):
                copy_verified(src,backup)
            with closing(app.connect(src)) as db,db:
                app.evidence(db,{"title":"later","source":"synthetic://later","body":"later"})
            self.assertEqual(verify(backup)["evidence"],3)
            self.assertEqual(copy_verified(backup,restored),counts)
            with closing(app.connect(restored)) as db:
                self.assertEqual(len(app.workflows(db)["workflows"]),1)

    def test_invalid_source_not_published(self):
        with tempfile.TemporaryDirectory() as directory:
            src=Path(directory)/"invalid.db"
            dest=Path(directory)/"backup.db"
            src.write_text("not a database")
            with self.assertRaises(Exception):
                copy_verified(src,dest)
            self.assertFalse(dest.exists())
            self.assertEqual(list(Path(directory).glob(".researchos-*")),[])

    def test_bounded_server_readiness(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"workspace.db"
            app.init(path)
            server=BoundedServer(("127.0.0.1",0),app.handler(path,"test-token-long-enough-for-tests"),workers=1,socket_timeout=3)
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                base="http://127.0.0.1:"+str(server.server_port)
                with urllib.request.urlopen(base+"/ready",timeout=4) as response:
                    self.assertEqual(response.status,200)
                # Explicitly occupy the only permit to test the overload response.
                # The first HTTP request may still be releasing its permit.
                self.assertTrue(server.slots.acquire(timeout=4))
                try:
                    with socket.create_connection(server.server_address,timeout=4) as sock:
                        sock.sendall(b"GET /health HTTP/1.0\r\n\r\n")
                        self.assertIn(b"503 Service Unavailable",sock.recv(4096))
                finally:
                    server.slots.release()
            finally:
                server.shutdown()
                server.server_close()
                thread.join()
