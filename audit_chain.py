"""Workspace-local SHA-256 audit linkage and externally retained checkpoints.

Unkeyed hashes detect inconsistency, not authenticity against a database writer.
"""
import argparse
import hashlib
import hmac
import json
import re
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path

VERSION="audit-sha256-v1"
MARKER="audit-chain:"+VERSION
FIELDS=("id","action","target","created","actor")
CHECKPOINT_FIELDS={"version","chain_id","event_count","last_id","head"}

def digest(value):
    return hashlib.sha256(json.dumps(value,ensure_ascii=True,sort_keys=True,
        separators=(",",":"),allow_nan=False).encode("ascii")).hexdigest()

def genesis(chain_id):
    return digest({"version":VERSION,"chain_id":chain_id,"genesis":True})

def event_hash(chain_id,previous,row):
    return digest({"version":VERSION,"chain_id":chain_id,"previous":previous,
                   "event":dict(zip(FIELDS,row))})

def metadata(db):
    row=db.execute("SELECT chain_id,event_count,last_id,head FROM audit_chain_meta WHERE singleton=1").fetchone()
    if row is None or not isinstance(row[0],str) or not re.fullmatch(r"[0-9a-f]{32}",row[0]):
        raise ValueError("Missing or invalid audit chain metadata")
    return dict(zip(("chain_id","event_count","last_id","head"),row))

def checkpoint_shape(anchor):
    if not isinstance(anchor,dict) or set(anchor)!=CHECKPOINT_FIELDS or anchor["version"]!=VERSION:
        raise ValueError("Invalid audit checkpoint")
    if (not isinstance(anchor["chain_id"],str) or not re.fullmatch(r"[0-9a-f]{32}",anchor["chain_id"])
        or not isinstance(anchor["head"],str) or not re.fullmatch(r"[0-9a-f]{64}",anchor["head"])
        or type(anchor["event_count"]) is not int or type(anchor["last_id"]) is not int
        or not 0<=anchor["event_count"]<=anchor["last_id"]<2**63):
        raise ValueError("Invalid audit checkpoint")

def inspect(db,anchor=None):
    """Verify the entire current chain and, optionally, a trusted historical prefix."""
    if anchor is not None:
        checkpoint_shape(anchor)
    meta=metadata(db)
    chain_id=meta["chain_id"]
    previous=genesis(chain_id)
    count,last=0,0
    matched=anchor is None
    if anchor is not None:
        if anchor["chain_id"]!=chain_id:
            raise ValueError("Audit checkpoint belongs to a different chain")
        if anchor["event_count"]==0:
            matched=anchor["last_id"]==0 and hmac.compare_digest(anchor["head"],previous)
    actions=set()
    for row in db.execute("""SELECT a.id,a.action,a.target,a.created,a.actor,c.previous,c.digest
        FROM audit a LEFT JOIN audit_chain c ON c.audit_id=a.id ORDER BY a.id"""):
        i,action,target,created,actor,prior,current=row
        if type(i) is not int or i<=last or any(not isinstance(v,str) for v in (action,target,created,actor,prior,current)):
            raise ValueError("Audit chain event missing or malformed")
        expected=event_hash(chain_id,previous,row[:5])
        if not hmac.compare_digest(prior,previous) or not hmac.compare_digest(current,expected):
            raise ValueError("Audit chain event mismatch")
        previous,last,count=current,i,count+1
        actions.add(action)
        if anchor is not None and count==anchor["event_count"]:
            matched=last==anchor["last_id"] and hmac.compare_digest(previous,anchor["head"])
    if (db.execute("SELECT COUNT(*) FROM audit_chain").fetchone()[0]!=count
        or meta["event_count"]!=count or meta["last_id"]!=last or meta["head"]!=previous):
        raise ValueError("Audit chain head or coverage mismatch")
    if not matched:
        raise ValueError("Trusted audit checkpoint does not match chain prefix")
    return {"status":"verified","checkpoint":{"version":VERSION,"chain_id":chain_id,
            "event_count":count,"last_id":last,"head":previous},
            "distinct_action_count":len(actions),"external_checkpoint_checked":anchor is not None,
            "limitations":"Local audit consistency only; no event completeness, signature, trusted timestamp or compliance certification."}

def migrate(db):
    exists=db.execute("SELECT 1 FROM markers WHERE name=?",(MARKER,)).fetchone()
    if exists:
        inspect(db)
        return
    db.execute("""CREATE TABLE audit_chain(audit_id INTEGER PRIMARY KEY REFERENCES audit(id),
                previous TEXT NOT NULL,digest TEXT NOT NULL)""")
    db.execute("""CREATE TABLE audit_chain_meta(singleton INTEGER PRIMARY KEY CHECK(singleton=1),
                chain_id TEXT NOT NULL,event_count INTEGER NOT NULL,last_id INTEGER NOT NULL,head TEXT NOT NULL)""")
    chain_id=secrets.token_hex(16)
    previous=genesis(chain_id)
    count,last=0,0
    for row in db.execute("SELECT id,action,target,created,actor FROM audit ORDER BY id"):
        current=event_hash(chain_id,previous,row)
        db.execute("INSERT INTO audit_chain VALUES(?,?,?)",(row[0],previous,current))
        previous,last,count=current,row[0],count+1
    db.execute("INSERT INTO audit_chain_meta VALUES(1,?,?,?,?)",(chain_id,count,last,previous))
    db.execute("INSERT INTO markers(name) VALUES(?)",(MARKER,))
    inspect(db)

def append(db,action,target,created,actor):
    """Caller owns the transaction; audit and linkage commit or roll back together."""
    cur=db.execute("INSERT INTO audit(action,target,created,actor) VALUES(?,?,?,?)",(action,target,created,actor))
    meta=metadata(db)
    i=cur.lastrowid
    if i<=meta["last_id"]:
        raise ValueError("Audit sequence regressed")
    current=event_hash(meta["chain_id"],meta["head"],(i,action,target,created,actor))
    db.execute("INSERT INTO audit_chain VALUES(?,?,?)",(i,meta["head"],current))
    db.execute("UPDATE audit_chain_meta SET event_count=event_count+1,last_id=?,head=? WHERE singleton=1",(i,current))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=("verify","checkpoint"))
    parser.add_argument("database")
    parser.add_argument("--checkpoint",dest="anchor")
    args=parser.parse_args()
    try:
        anchor=None
        if args.anchor:
            if args.action!="verify":
                raise ValueError("Checkpoint input is only for verification")
            with open(args.anchor,"rb") as stream:
                raw=stream.read(8193)
            if len(raw)>8192:
                raise ValueError("Checkpoint exceeds size limit")
            from security_controls import strict_json
            anchor=strict_json(raw)
            checkpoint_shape(anchor)
        uri=Path(args.database).resolve().as_uri()+"?mode=ro"
        with closing(sqlite3.connect(uri,uri=True,timeout=3)) as db:
            db.execute("BEGIN")
            report=inspect(db,anchor)
        print(json.dumps(report["checkpoint"] if args.action=="checkpoint" else report,indent=2))
    except (ValueError,OSError,sqlite3.Error,TypeError,UnicodeError):
        parser.exit(1,"Audit verification failed; preserve the database and trusted checkpoint for investigation.\n")

if __name__=="__main__":
    main()
