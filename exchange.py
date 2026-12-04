"""Versioned offline evidence exchange. Checksums are not signatures."""
import hashlib
import hmac
import json
import re

FORMAT = "researchos.evidence"
VERSION = "1.0"

def digest(payload):
    canonical=json.dumps(payload,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)
    return hashlib.sha256(canonical.encode("ascii")).hexdigest()

def namespace(value):
    if not isinstance(value,str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}",value):
        raise ValueError("Invalid source_system")
    return value

def export_bundle(db,data,max_body):
    if set(data)!={"source_system","evidence_ids","confirm_export"} or data["confirm_export"] is not True:
        raise ValueError("Explicit export confirmation and selected IDs required")
    system=namespace(data["source_system"])
    ids=data["evidence_ids"]
    if not isinstance(ids,list) or not 1<=len(ids)<=50 or any(type(i) is not int or not 1<=i<10**18 for i in ids):
        raise ValueError("Provide 1–50 valid evidence IDs")
    if len(ids)!=len(set(ids)):
        raise ValueError("Duplicate evidence ID")
    items=[]
    for i in sorted(ids):
        row=db.execute("SELECT title,source,body,classification,lifecycle,preservation_hold FROM evidence WHERE id=?",(i,)).fetchone()
        if row is None:
            raise ValueError("Unknown evidence ID")
        if row["classification"]=="restricted" or row["lifecycle"]=="archived" or row["preservation_hold"]:
            raise ValueError("Selected evidence is not eligible for exchange export")
        items.append({"external_id":"evidence:"+str(i),"title":row["title"],"source":row["source"],"body":row["body"]})
    payload={"format":FORMAT,"version":VERSION,"source_system":system,"items":items}
    bundle={**payload,"sha256":digest(payload)}
    if len(json.dumps(bundle,ensure_ascii=True).encode("ascii"))>max_body:
        raise ValueError("Bundle exceeds import request limit; select fewer records")
    return bundle

def import_bundle(db,bundle,create_evidence,import_batch):
    if set(bundle)!={"format","version","source_system","items","sha256"}:
        raise ValueError("Invalid exchange envelope")
    if bundle["format"]!=FORMAT or bundle["version"]!=VERSION:
        raise ValueError("Unsupported exchange format or version")
    system=namespace(bundle["source_system"])
    checksum=bundle["sha256"]
    if not isinstance(checksum,str) or not re.fullmatch(r"[0-9a-f]{64}",checksum):
        raise ValueError("Invalid checksum")
    payload={k:v for k,v in bundle.items() if k!="sha256"}
    if not hmac.compare_digest(checksum,digest(payload)):
        raise ValueError("Bundle checksum mismatch")
    result=import_batch(db,{"source_system":system,"items":bundle["items"]},create_evidence)
    return {**result,"format":FORMAT,"version":VERSION,"sha256":checksum}
