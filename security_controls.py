"""Bounded input parsing, request framing and process-local principal budgets."""
import json
import math
import re
from threading import Lock
from time import monotonic

VERSION="local-hardening-v1"
MAX_DEPTH=32
MAX_NODES=20000

def pairs(items):
    out={}
    for key,value in items:
        if key in out:
            raise ValueError("Duplicate JSON member")
        out[key]=value
    return out

def integer(value):
    if len(value.lstrip("-"))>64:
        raise ValueError("JSON integer too large")
    return int(value)

def finite(value):
    number=float(value)
    if not math.isfinite(number):
        raise ValueError("Non-finite JSON number")
    return number

def reject_constant(value):
    raise ValueError("Non-finite JSON number")

def strict_json(raw):
    """UTF-8 only, no duplicate members, nonfinite values or lone surrogates."""
    try:
        if isinstance(raw,bytes):
            raw=raw.decode("utf-8")
        result=json.loads(raw,object_pairs_hook=pairs,parse_int=integer,
                          parse_float=finite,parse_constant=reject_constant)
        pending=[(result,0)]
        count=0
        while pending:
            node,depth=pending.pop()
            count+=1
            if count>MAX_NODES or depth>MAX_DEPTH:
                raise ValueError("JSON structure exceeds limit")
            if isinstance(node,str):
                node.encode("utf-8")
            elif isinstance(node,dict):
                for key,value in node.items():
                    key.encode("utf-8")
                    pending.append((value,depth+1))
            elif isinstance(node,list):
                pending.extend((value,depth+1) for value in node)
        return result
    except (UnicodeError,RecursionError,json.JSONDecodeError):
        raise ValueError("Invalid UTF-8 JSON") from None

def framing(headers,method,max_body):
    """Return (error status, error message, length); reject ambiguous framing."""
    for name in ("Authorization","Content-Length","Content-Type","Host","X-ResearchOS-Auth"):
        if len(headers.get_all(name,[]))>1:
            return 400,"Duplicate request header",0
    if headers.get_all("Transfer-Encoding",[]) or headers.get_all("Content-Encoding",[]):
        return 400,"Encoded or transfer-encoded requests are unsupported",0
    if headers.get_all("Expect",[]):
        return 417,"Expect header is unsupported",0
    lengths=headers.get_all("Content-Length",[])
    raw=lengths[0] if lengths else "0"
    if not re.fullmatch(r"[0-9]{1,10}",raw):
        return 400,"Invalid Content-Length",0
    length=int(raw)
    if method=="GET":
        return (400,"GET request body is unsupported",0) if length else (None,None,0)
    if not 0<length<=max_body:
        return 413,"Invalid request size",0
    if headers.get_content_type()!="application/json":
        return 415,"JSON required",0
    return None,None,length

class PrincipalBudget:
    """Fixed-cardinality token buckets keyed only by configured principals."""
    def __init__(self,keys,burst=120,per_minute=120,clock=monotonic):
        self.clock=clock
        self.burst=burst
        self.rate=per_minute/60
        self.lock=Lock()
        now=clock()
        self.buckets={key:(float(burst),now) for key in keys}

    def consume(self,key):
        with self.lock:
            now=self.clock()
            if key not in self.buckets:
                return False
            tokens,last=self.buckets[key]
            tokens=min(self.burst,tokens+max(0,now-last)*self.rate)
            accepted=tokens>=1
            self.buckets[key]=(tokens-1 if accepted else tokens,now)
            return accepted
