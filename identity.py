"""Local named bearer principals and fail-closed route permissions."""
import hmac
import json
import re
from dataclasses import dataclass
from contextvars import ContextVar

@dataclass(frozen=True)
class Principal:
    name: str
    role: str

ACTOR = ContextVar("actor",default="local-system")
ROLES = {"admin","researcher","reviewer","viewer","connector"}
READ_ROUTES = {"/api/state","/api/overview","/api/graph","/api/workflows","/api/me","/api/capabilities","/api/portfolio"}
WRITE_ROUTES = {
    "viewer": {"/api/search"},
    "connector": {"/api/import","/api/exchange/import"},
    "researcher": {"/api/search","/api/evidence","/api/import","/api/briefs","/api/experiments","/api/workflows","/api/evaluations","/api/exchange/export","/api/exchange/import","/api/pilot-plans","/api/grounded-drafts","/api/ab-plans","/api/ab-analyses","/api/strategic-objectives","/api/kpi-observations","/api/strategic-initiatives"},
    "reviewer": {"/api/search","/api/decisions","/api/workflow-reviews","/api/pilot-assessments","/api/claim-reviews","/api/initiative-reviews"},
}
ADMIN_ROUTES = set.union(*WRITE_ROUTES.values()) | {"/api/demo","/api/lifecycle","/api/search-index"}

def credentials(admin_token, named_json=""):
    entries = [(admin_token,Principal("local-admin","admin"))]
    if named_json:
        rows=json.loads(named_json)
        if not isinstance(rows,list) or len(rows)>100:
            raise ValueError("Named credentials must be a list of at most 100 entries")
        for row in rows:
            if not isinstance(row,dict) or set(row)!={"name","role","token"}:
                raise ValueError("Invalid named credential")
            name,role,token=row["name"],row["role"],row["token"]
            if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9_.@-]{1,80}",name):
                raise ValueError("Invalid principal name")
            if not isinstance(role,str) or role not in ROLES:
                raise ValueError("Invalid principal role")
            if role=="connector" and not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}",name):
                raise ValueError("Connector principal name must be a valid source namespace")
            entries.append((token,Principal(name,role)))
    tokens=set()
    names=set()
    for token,principal in entries:
        if not isinstance(token,str) or not re.fullmatch(r"[A-Za-z0-9_-]{24,256}",token):
            raise ValueError("Tokens must be 24–256 URL-safe characters")
        if token in tokens or principal.name in names:
            raise ValueError("Duplicate token or principal name")
        tokens.add(token)
        names.add(principal.name)
    return tuple(entries)

def authenticate(header,entries):
    supplied=header.encode("utf-8")
    found=None
    for token,principal in entries:
        if hmac.compare_digest(supplied,("Bearer "+token).encode("utf-8")):
            found=principal
    return found

def allowed(principal,method,path):
    if method=="GET":
        if principal.role=="connector":
            return path in ("/api/me","/api/capabilities")
        if path in ("/api/metrics","/api/lifecycle","/api/search-index","/api/audit-integrity"):
            return principal.role=="admin"
        return path in READ_ROUTES or re.fullmatch(r"/api/evidence/[1-9][0-9]{0,17}",path) is not None
    if method=="POST":
        return path in (ADMIN_ROUTES if principal.role=="admin" else WRITE_ROUTES[principal.role])
    return False

def known_route(method,path):
    return allowed(Principal("local-admin","admin"),method,path)

def constrain(principal,path,data):
    if principal.role=="connector" and data.get("source_system")!=principal.name:
        raise PermissionError("Connector source namespace must match its configured identity")
    if principal.role!="admin":
        if path=="/api/evidence" and data.get("shareable",False) is not False:
            raise PermissionError("Only administrators may mark evidence shareable")
        if path in ("/api/briefs","/api/grounded-drafts") and data.get("external",False) is not False:
            raise PermissionError("Only administrators may request external model synthesis")
    if path in ("/api/decisions","/api/workflow-reviews"):
        # Retain legacy display label for compatibility; identity is recorded separately.
        data={**data,"actor":principal.name}
    return data
