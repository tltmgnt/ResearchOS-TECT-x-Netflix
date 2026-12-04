"""Opt-in OAuth access-token introspection with local, deny-by-default mappings.

Not an OIDC browser login implementation. Never discover an endpoint from a token.
"""
import base64
import json
import re
import ssl
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from threading import BoundedSemaphore
from identity import Principal, allowed
from security_controls import strict_json, PrincipalBudget

VERSION="introspection-v1"
MAX_RESPONSE=64*1024
REQUIRED_SCOPE="researchos.access"

class Unavailable(Exception):
    pass

class Busy(Exception):
    pass

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return None

@dataclass(frozen=True)
class Mapping:
    workspace: object
    principal: Principal
    routes: frozenset

def endpoint(value):
    if not isinstance(value,str) or not value or len(value)>2048 or any(ord(c)<=32 or ord(c)==127 for c in value) or "\\" in value:
        raise ValueError("Invalid federation URL")
    u=urllib.parse.urlsplit(value)
    if u.scheme!="https" or not u.hostname or u.username is not None or u.password is not None or u.query or u.fragment:
        raise ValueError("Federation URLs must be configured HTTPS URLs without credentials or query")
    if u.port is not None and not 1<=u.port<=65535:
        raise ValueError("Invalid federation port")
    return value

def text(value,limit=256):
    if not isinstance(value,str) or not value.strip() or len(value)>limit or any(ord(c)<32 or ord(c)==127 for c in value):
        raise ValueError("Invalid federation setting")
    return value

def route_key(method,path):
    if method=="GET" and re.fullmatch(r"/api/evidence/[1-9][0-9]{0,17}",path):
        path="/api/evidence/{id}"
    return method+" "+path

class Federation:
    def __init__(self,config,spaces):
        required={"issuer","introspection_url","audience","client_id","client_secret","authorized_client_id","mappings"}
        if not isinstance(config,dict) or set(config)!=required:
            raise ValueError("Invalid federation configuration")
        self.issuer=endpoint(config["issuer"])
        self.url=endpoint(config["introspection_url"])
        self.audience=text(config["audience"])
        self.client_id=text(config["client_id"])
        self.client_secret=text(config["client_secret"],2048)
        self.authorized_client=text(config["authorized_client_id"])
        by_name={s.name:s for s in spaces}
        reserved={(s.name,p.name) for s in spaces for _,p in s.entries}
        self.mappings={}
        rows=config["mappings"]
        if not isinstance(rows,list) or not 1<=len(rows)<=100:
            raise ValueError("Configure 1–100 federated subject mappings")
        for row in rows:
            if not isinstance(row,dict) or set(row)!={"subject","workspace","name","role","routes"}:
                raise ValueError("Invalid federation mapping")
            subject=text(row["subject"],512)
            space=by_name.get(row["workspace"]) if isinstance(row["workspace"],str) else None
            name=row["name"]
            role=row["role"]
            if (space is None or subject in self.mappings or not isinstance(name,str)
                or not re.fullmatch(r"fed-[A-Za-z0-9_.-]{1,76}",name)
                or (space.name,name) in reserved or role not in ("viewer","researcher","reviewer")):
                raise ValueError("Invalid or duplicate federation mapping")
            principal=Principal(name,role)
            routes=row["routes"]
            if not isinstance(routes,list) or not 1<=len(routes)<=100 or any(not isinstance(r,str) for r in routes):
                raise ValueError("Invalid federation route allowlist")
            if len(set(routes))!=len(routes):
                raise ValueError("Duplicate federation route")
            for r in routes:
                method,sep,path=r.partition(" ")
                sample="/api/evidence/1" if path=="/api/evidence/{id}" else path
                if not sep or not allowed(principal,method,sample) or r!=route_key(method,sample):
                    raise ValueError("Federated route exceeds role or is not canonical")
            reserved.add((space.name,name))
            self.mappings[subject]=Mapping(space,principal,frozenset(routes))
        self.budget=PrincipalBudget(["federation"],burst=30,per_minute=60)
        self.slots=BoundedSemaphore(4)

    def introspect(self,token):
        # OAuth client_secret_basic: form-encode each credential before joining.
        auth=base64.b64encode((urllib.parse.quote_plus(self.client_id)+":"+urllib.parse.quote_plus(self.client_secret)).encode("ascii")).decode("ascii")
        body=urllib.parse.urlencode({"token":token,"token_type_hint":"access_token"}).encode("ascii")
        req=urllib.request.Request(self.url,data=body,method="POST",
            headers={"Authorization":"Basic "+auth,"Content-Type":"application/x-www-form-urlencoded","Accept":"application/json"})
        try:
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),
                urllib.request.HTTPSHandler(context=ssl.create_default_context()))
            with opener.open(req,timeout=5) as response:
                if response.status!=200:
                    raise ValueError("Unexpected provider response")
                raw=response.read(MAX_RESPONSE+1)
            if len(raw)>MAX_RESPONSE:
                raise ValueError("Oversize provider response")
            return strict_json(raw)
        except Exception:
            raise Unavailable("Identity provider unavailable") from None

    def resolve_claims(self,claims,now):
        if not isinstance(claims,dict) or claims.get("active") is not True:
            return None
        if claims.get("iss")!=self.issuer or claims.get("client_id")!=self.authorized_client:
            return None
        aud=claims.get("aud")
        if isinstance(aud,str):
            aud=[aud]
        if not isinstance(aud,list) or not all(isinstance(a,str) for a in aud) or self.audience not in aud:
            return None
        exp=claims.get("exp")
        nbf=claims.get("nbf",0)
        if type(exp) is not int or type(nbf) is not int or exp<=now or nbf>now:
            return None
        scope=claims.get("scope")
        typ=claims.get("token_type")
        subject=claims.get("sub")
        if not isinstance(scope,str) or REQUIRED_SCOPE not in scope.split() or not isinstance(typ,str) or typ.lower()!="bearer" or not isinstance(subject,str):
            return None
        # Ignore provider role, group, email and workspace claims entirely.
        return self.mappings.get(subject)

    def authenticate(self,header):
        if not re.fullmatch(r"Bearer [A-Za-z0-9._~+/-]{1,4096}={0,8}",header):
            return None
        if not self.budget.consume("federation") or not self.slots.acquire(blocking=False):
            raise Busy("Federation request budget exhausted")
        try:
            return self.resolve_claims(self.introspect(header[7:]),time.time())
        finally:
            self.slots.release()

def configure(raw,spaces):
    return Federation(strict_json(raw),spaces) if raw else None
