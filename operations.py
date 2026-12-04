"""Local SQLite backup/restore and readiness utilities.

Backups contain all workspace data. Never put them in Git.
"""
import argparse
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
import audit_chain

REQUIRED = {"evidence","records","audit","markers","imported_evidence","workflow_reviews","search_docs","search_postings","audit_chain","audit_chain_meta"}

def readonly(path):
    return sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True,timeout=3)

def check_schema(db):
    tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not REQUIRED <= tables:
        raise ValueError("Missing required workspace tables")
    if "actor" not in {r[1] for r in db.execute("PRAGMA table_info(audit)")}:
        raise ValueError("Workspace audit schema needs migration")
    if not {"classification","lifecycle","retention_review_on","preservation_hold"} <= {r[1] for r in db.execute("PRAGMA table_info(evidence)")}:
        raise ValueError("Workspace lifecycle schema needs migration")

def verify(path):
    with closing(readonly(path)) as db:
        db.execute("BEGIN")
        check_schema(db)
        if db.execute("PRAGMA integrity_check").fetchall()!=[("ok",)]:
            raise ValueError("SQLite integrity check failed")
        if db.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise ValueError("SQLite foreign key check failed")
        if db.execute("SELECT COUNT(*) FROM search_docs").fetchone()[0]!=db.execute("SELECT COUNT(*) FROM evidence").fetchone()[0]:
            raise ValueError("Search index coverage mismatch")
        audit_chain.inspect(db)
        return {table:db.execute("SELECT COUNT(*) FROM "+table).fetchone()[0]
                for table in sorted(REQUIRED)}

def ready(path):
    try:
        with closing(readonly(path)) as db:
            check_schema(db)
            db.execute("SELECT id FROM evidence LIMIT 1").fetchone()
        return True
    except (sqlite3.Error,ValueError,OSError):
        return False

def copy_verified(source,destination):
    """SQLite snapshot to a new destination, published only after verification."""
    dest=Path(destination).absolute()
    if dest.exists() or dest.is_symlink():
        raise FileExistsError("Destination already exists; refusing overwrite")
    if not dest.parent.is_dir():
        raise ValueError("Destination directory must already exist")
    fd,temp=tempfile.mkstemp(prefix=".researchos-",suffix=".db",dir=dest.parent)
    os.close(fd)
    try:
        with closing(readonly(source)) as src, closing(sqlite3.connect(temp)) as out:
            check_schema(src)
            src.backup(out)
        counts=verify(temp)
        with open(temp,"rb") as stream:
            os.fsync(stream.fileno())
        # Atomic no-clobber publish on the same filesystem.
        os.link(temp,dest)
        return counts
    finally:
        Path(temp).unlink(missing_ok=True)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest="action",required=True)
    for name in ("backup","restore"):
        sub=subs.add_parser(name)
        sub.add_argument("source")
        sub.add_argument("destination")
    sub=subs.add_parser("verify")
    sub.add_argument("source")
    args=parser.parse_args()
    try:
        counts=verify(args.source) if args.action=="verify" else copy_verified(args.source,args.destination)
    except (sqlite3.Error,OSError,ValueError) as exc:
        parser.exit(1,"Operation failed: "+str(exc)+"\n")
    print("Verified workspace snapshot: "+", ".join(f"{k}={v}" for k,v in counts.items()))

if __name__=="__main__":
    main()
