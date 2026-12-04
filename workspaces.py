"""Deployment-configured local workspace registry with credential-bound routing."""
import hmac
import json
import re
from dataclasses import dataclass
from pathlib import Path
from identity import credentials, Principal

@dataclass(frozen=True)
class Workspace:
    name: str
    path: Path
    entries: tuple

def registry(path,token,named_json="",workspace_json=""):
    rows=json.loads(workspace_json) if workspace_json else []
    if not isinstance(rows,list) or len(rows)>15:
        raise ValueError("Configure at most 15 additional workspaces")
    specs=[("default",path,token,named_json)]
    for row in rows:
        if not isinstance(row,dict) or set(row)!={"name","db","admin_token","principals"}:
            raise ValueError("Invalid workspace specification")
        if not isinstance(row["principals"],list):
            raise ValueError("Workspace principals must be an array")
        specs.append((row["name"],row["db"],row["admin_token"],json.dumps(row["principals"])))
    names=set()
    paths=set()
    inodes=set()
    tokens=set()
    result=[]
    for name,db,secret,principals in specs:
        if not isinstance(name,str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}",name) or name in names:
            raise ValueError("Invalid or duplicate workspace name")
        if not isinstance(db,(str,Path)) or not str(db) or str(db)==":memory:":
            raise ValueError("Workspace requires a file database")
        p=Path(db).resolve()
        if p in paths or not p.parent.is_dir() or (p.exists() and not p.is_file()):
            raise ValueError("Invalid or duplicate workspace database path")
        if p.exists():
            stat=p.stat()
            inode=(stat.st_dev,stat.st_ino)
            if inode in inodes:
                raise ValueError("Workspace databases alias the same file")
            inodes.add(inode)
        entries=credentials(secret,principals)
        for credential,_ in entries:
            if credential in tokens:
                raise ValueError("Credentials must be unique across workspaces")
            tokens.add(credential)
        names.add(name)
        paths.add(p)
        result.append(Workspace(name,p,entries))
    return tuple(result)

def authenticate_workspace(header,spaces):
    supplied=header.encode("utf-8")
    match=None
    for space in spaces:
        for token,principal in space.entries:
            if hmac.compare_digest(supplied,("Bearer "+token).encode("utf-8")):
                match=(space,principal)
    return match

def bind(db,space):
    """Reject accidental reassignment of an already bound database."""
    db.execute("BEGIN IMMEDIATE")
    rows=db.execute("SELECT name FROM markers WHERE name LIKE 'workspace-binding:%'").fetchall()
    marker="workspace-binding:"+space.name
    if rows and (len(rows)!=1 or rows[0][0]!=marker):
        raise ValueError("Database belongs to a different workspace")
    db.execute("INSERT OR IGNORE INTO markers(name) VALUES(?)",(marker,))
