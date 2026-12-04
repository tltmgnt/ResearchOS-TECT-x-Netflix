"""Explicit operator-run push client for authorized ResearchOS evidence."""
import argparse
import json
import os
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from security_controls import strict_json

MAX_BYTES=128*1024
MAX_RESPONSE=512*1024

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return None

def origin(value):
    if not isinstance(value,str) or any(ord(c)<=32 or ord(c)==127 for c in value):
        raise ValueError("Invalid destination origin")
    url=urllib.parse.urlsplit(value)
    if (url.scheme not in ("http","https") or not url.hostname or url.username is not None
            or url.password is not None or url.path not in ("","/") or url.query or url.fragment
            or "\\" in value):
        raise ValueError("Destination must be a bare HTTP(S) origin")
    if url.port is not None and not 1<=url.port<=65535:
        raise ValueError("Invalid port")
    if url.scheme=="http" and url.hostname not in ("127.0.0.1","::1"):
        raise ValueError("Plain HTTP requires literal loopback")
    return url.scheme+"://"+url.netloc

def load_payload(path):
    with Path(path).open("rb") as stream:
        raw=stream.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:
        raise ValueError("Input exceeds 128 KiB")
    payload=strict_json(raw)
    if not isinstance(payload,dict):
        raise ValueError("Expected JSON object")
    return payload

def push(destination,token,payload,kind="batch",confirm=False):
    if confirm is not True:
        raise ValueError("Explicit authorized-transfer confirmation required")
    base=origin(destination)
    if not isinstance(token,str) or not re.fullmatch(r"[A-Za-z0-9_-]{24,256}",token):
        raise ValueError("Invalid connector credential")
    if kind not in ("batch","exchange") or not isinstance(payload,dict):
        raise ValueError("Invalid payload or import type")
    raw=json.dumps(payload,ensure_ascii=True,allow_nan=False).encode("ascii")
    if len(raw)>MAX_BYTES:
        raise ValueError("Serialized payload exceeds 128 KiB")
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),
        urllib.request.HTTPSHandler(context=ssl.create_default_context()))
    def request(path,body=None):
        headers={"Authorization":"Bearer "+token,"Accept":"application/json"}
        if body is not None:
            headers["Content-Type"]="application/json"
        req=urllib.request.Request(base+path,data=body,headers=headers)
        try:
            with opener.open(req,timeout=15) as response:
                if response.status!=200:
                    raise ValueError("Unexpected destination status")
                result=response.read(MAX_RESPONSE+1)
        except urllib.error.HTTPError as exc:
            exc.close()
            raise ValueError("Destination rejected request (HTTP "+str(exc.code)+")") from None
        except OSError:
            raise ValueError("Destination connection failed") from None
        if len(result)>MAX_RESPONSE:
            raise ValueError("Destination response exceeds limit")
        parsed=strict_json(result)
        if not isinstance(parsed,dict):
            raise ValueError("Unexpected destination response")
        return parsed
    caps=request("/api/capabilities")
    exchange=caps.get("exchange")
    if (caps.get("api_version") not in ("1.1","1.2","1.3","1.4","1.5","1.6","1.7","1.8","1.9","2.0","2.1","2.2","2.3","2.4") or caps.get("role")!="connector"
            or not isinstance(exchange,dict) or exchange.get("push_client_supported") is not True
            or exchange.get("import_allowed") is not True):
        raise ValueError("Destination does not advertise compatible scoped connector access")
    if payload.get("source_system")!=exchange.get("connector_namespace"):
        raise ValueError("Payload namespace does not match connector identity")
    if kind=="exchange" and (payload.get("format")!=exchange.get("format") or payload.get("version")!=exchange.get("version")):
        raise ValueError("Incompatible exchange envelope")
    result=request("/api/import" if kind=="batch" else "/api/exchange/import",raw)
    if result.get("source_system")!=payload.get("source_system") or type(result.get("created")) is not int or not 0<=result["created"]<=50:
        raise ValueError("Unexpected import receipt; check destination before retrying")
    return {"status":"accepted","created":result["created"]}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--destination",required=True)
    parser.add_argument("--file",required=True)
    parser.add_argument("--kind",choices=("batch","exchange"),default="batch")
    parser.add_argument("--confirm-authorized-transfer",action="store_true")
    args=parser.parse_args()
    try:
        result=push(args.destination,os.environ.get("RESEARCHOS_CONNECTOR_TOKEN",""),
            load_payload(args.file),args.kind,args.confirm_authorized_transfer)
    except (ValueError,OSError,TypeError,OverflowError):
        parser.exit(1,"Transfer failed; verify destination, credential, namespace and input. Check destination before retrying.\n")
    print(json.dumps(result))

if __name__=="__main__":
    main()
