"""Offline, atomic import adapter for authorized evidence exports."""
import hashlib
import json
import re

def import_batch(db,data,create_evidence):
    system=data.get("source_system")
    if not isinstance(system,str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}",system):
        raise ValueError("Invalid source_system")
    items=data.get("items")
    if not isinstance(items,list) or not 1<=len(items)<=50:
        raise ValueError("Import requires 1–50 items")
    # A single transaction protects deduplication under concurrent imports.
    db.execute("BEGIN IMMEDIATE")
    results=[]
    seen=set()
    for item in items:
        if not isinstance(item,dict) or set(item)!={"external_id","title","source","body"}:
            raise ValueError("Each item requires only external_id, title, source and body")
        external=item["external_id"]
        if not isinstance(external,str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}",external) or external in seen:
            raise ValueError("Invalid or duplicate external_id in batch")
        seen.add(external)
        payload={}
        for field,limit in (("title",200),("source",500),("body",20000)):
            value=item[field]
            if not isinstance(value,str) or not value.strip() or len(value)>limit:
                raise ValueError("Invalid import "+field)
            payload[field]=value.strip()
        digest=hashlib.sha256(json.dumps(payload,sort_keys=True,ensure_ascii=False).encode("utf-8")).hexdigest()
        old=db.execute("SELECT evidence_id,digest FROM imported_evidence WHERE source_system=? AND external_id=?",(system,external)).fetchone()
        if old:
            if old["digest"]!=digest:
                raise ValueError("Conflicting content for existing external_id: "+external)
            results.append({"external_id":external,"evidence_id":old["evidence_id"],"status":"existing"})
            continue
        evidence_id=create_evidence(db,{**payload,"shareable":False})["id"]
        db.execute("INSERT INTO imported_evidence(source_system,external_id,evidence_id,digest) VALUES(?,?,?,?)",
                   (system,external,evidence_id,digest))
        results.append({"external_id":external,"evidence_id":evidence_id,"status":"created"})
    return {"source_system":system,"items":results,"created":sum(x["status"]=="created" for x in results)}
