"""Offline controlled-vocabulary retrieval and provenance graph."""
import json
import re

# Deliberately small, auditable domain vocabulary. Related terms are not synonyms.
CONCEPTS = {
    "discovery": ("discovery", "discoverability", "findability", "browsing", "catalog navigation"),
    "playback": ("playback", "buffering", "startup latency", "streaming quality", "rebuffering"),
    "experimentation": ("experiment", "experiments", "experimentation", "a/b test", "control group", "treatment group"),
    "personalization": ("personalization", "recommendations", "recommender", "tailored suggestions"),
    "accessibility": ("accessibility", "captions", "subtitles", "audio description"),
    "retention": ("retention", "churn", "cancellation", "renewal"),
    "research": ("research", "interview", "interviews", "usability", "qualitative study"),
}

def normalize(text):
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))

def concepts(text):
    padded = " " + normalize(text) + " "
    return {name for name, aliases in CONCEPTS.items()
            if any(" " + normalize(alias) + " " in padded for alias in aliases)}

def semantic_score(question, document):
    return sorted(concepts(question) & concepts(document))

def graph(db, limit=100):
    """Recent evidence and records plus all evidence referenced by selected records."""
    nodes = {}
    edges = set()
    def node(key, kind, label, **extra):
        nodes[key] = {"id":key,"kind":kind,"label":label,**extra}
    def edge(source, relation, target):
        edges.add((source,relation,target))
    records = db.execute("SELECT * FROM records ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    evidence_rows = {r["id"]:r for r in db.execute("SELECT * FROM evidence ORDER BY id DESC LIMIT ?", (limit,))}
    for row in records:
        payload = json.loads(row["payload"])
        key = "record:" + str(row["id"])
        node(key,row["kind"],payload.get("title") or payload.get("name") or payload.get("question") or row["kind"])
        ids = [r["id"] for r in payload.get("evidence", [])] if row["kind"]=="brief" else payload.get("evidence_ids",[])
        for i in ids:
            if i not in evidence_rows:
                found = db.execute("SELECT * FROM evidence WHERE id=?", (i,)).fetchone()
                if found is not None:
                    evidence_rows[i] = found
            if i in evidence_rows:
                edge(key,"references","evidence:"+str(i))
    for row in records:
        if row["kind"]=="review":
            parent="record:"+str(json.loads(row["payload"])["workflow_id"])
            if parent in nodes:
                edge("record:"+str(row["id"]),"reviews",parent)
    for row in records:
        if row["kind"]=="ab_analysis":
            parent="record:"+str(json.loads(row["payload"])["plan_id"])
            if parent in nodes:
                edge("record:"+str(row["id"]),"analyzes",parent)
    for row in records:
        payload=json.loads(row["payload"])
        key="record:"+str(row["id"])
        if row["kind"] in ("kpi_observation","strategic_initiative"):
            parent="record:"+str(payload["objective_id"])
            if parent in nodes:
                edge(key,"measures" if row["kind"]=="kpi_observation" else "aligns_to",parent)
        if row["kind"]=="strategic_initiative":
            for ref in payload["related_records"]:
                parent="record:"+str(ref["id"])
                if parent in nodes:
                    edge(key,"references_record",parent)
        if row["kind"]=="initiative_review":
            parent="record:"+str(payload["initiative_id"])
            if parent in nodes:
                edge(key,"reviews",parent)
    for i,row in sorted(evidence_rows.items()):
        key = "evidence:"+str(i)
        node(key,"evidence",row["title"],evidence_id=i)
        for topic in sorted(concepts(row["title"]+" "+row["body"])):
            target="topic:"+topic
            node(target,"topic",topic)
            edge(key,"mentions_topic",target)
    return {"nodes":list(nodes.values()),
            "edges":[{"source":s,"relation":r,"target":t} for s,r,t in sorted(edges)],
            "scope":{"recent_record_limit":limit,"recent_evidence_limit":limit,
                     "includes_older_referenced_evidence":True},
            "limitations":"Topic edges are vocabulary-derived associations, not verified facts or causal claims. Reference edges are stored evidence links."}
