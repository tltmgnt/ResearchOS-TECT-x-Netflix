"""Transactional workspace-local inverted index preserving existing retrieval scores."""
from collections import Counter,defaultdict
import math
import re
from knowledge import concepts
import ranking

VERSION="postings-v1"
MARKER="search-index:"+VERSION
ELIGIBLE="e.lifecycle='active' AND (?=0 OR (e.shareable=1 AND e.classification!='restricted' AND e.preservation_hold=0))"

def legacy(text,stop_words):
    return set(re.findall(r"[a-z0-9]+",text.lower()))-stop_words

def migrate(db,stop_words):
    # Individual DDL statements preserve the surrounding migration transaction.
    db.execute("CREATE TABLE IF NOT EXISTS search_docs(evidence_id INTEGER PRIMARY KEY REFERENCES evidence(id) ON DELETE CASCADE, length INTEGER NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS search_postings(kind TEXT NOT NULL,term TEXT NOT NULL,evidence_id INTEGER NOT NULL REFERENCES search_docs(evidence_id) ON DELETE CASCADE,weight INTEGER NOT NULL,PRIMARY KEY(kind,term,evidence_id)) WITHOUT ROWID")
    db.execute("CREATE INDEX IF NOT EXISTS search_postings_document ON search_postings(evidence_id)")
    db.execute("CREATE INDEX IF NOT EXISTS records_kind_id ON records(kind,id)")
    db.execute("CREATE INDEX IF NOT EXISTS evidence_lifecycle ON evidence(lifecycle,shareable,classification,preservation_hold)")
    if not db.execute("SELECT 1 FROM markers WHERE name=?",(MARKER,)).fetchone() or db.execute("SELECT COUNT(*) FROM search_docs").fetchone()[0]!=db.execute("SELECT COUNT(*) FROM evidence").fetchone()[0]:
        rebuild(db,stop_words)

def add(db,i,title,body,stop_words):
    weights=Counter(legacy(body,stop_words))
    weights.update({t:2 for t in legacy(title,stop_words)})
    words=ranking.tokens(title,stop_words)*2+ranking.tokens(body,stop_words)
    hybrid=Counter(words)
    tags=concepts(title+" "+body)
    db.execute("INSERT INTO search_docs VALUES(?,?)",(i,len(words)))
    db.executemany("INSERT INTO search_postings VALUES(?,?,?,?)",
        ((kind,term,i,weight) for kind,items in
        (("legacy",weights),("hybrid",hybrid),("concept",{tag:1 for tag in tags})) for term,weight in items.items()))

def rebuild(db,stop_words):
    db.execute("DELETE FROM search_postings")
    db.execute("DELETE FROM search_docs")
    for row in db.execute("SELECT id,title,body FROM evidence"):
        add(db,row["id"],row["title"],row["body"],stop_words)
    db.execute("DELETE FROM markers WHERE name LIKE 'search-index:%'")
    db.execute("INSERT INTO markers VALUES(?)",(MARKER,))
    return status(db)

def status(db):
    total=db.execute("SELECT COUNT(*) FROM evidence").fetchone()[0]
    indexed=db.execute("SELECT COUNT(*) FROM search_docs").fetchone()[0]
    return {"version":VERSION,"evidence_count":total,"indexed_count":indexed,
            "posting_count":db.execute("SELECT COUNT(*) FROM search_postings").fetchone()[0],
            "coverage_matches":total==indexed,
            "limitations":"Count parity does not prove content integrity. Use trusted API writes; rebuild after offline maintenance."}

def postings(db,kind,terms,shareable_only):
    terms=sorted(terms)
    for offset in range(0,len(terms),400):
        part=terms[offset:offset+400]
        marks=",".join("?" for _ in part)
        yield from db.execute("SELECT p.evidence_id,p.term,p.weight,d.length FROM search_postings p "
            "JOIN search_docs d ON d.evidence_id=p.evidence_id JOIN evidence e ON e.id=d.evidence_id "
            "WHERE p.kind=? AND p.term IN ("+marks+") AND "+ELIGIBLE,
            (kind,*part,int(shareable_only)))

def retrieve(db,question,stop_words,shareable_only=False,mode="lexical"):
    # One read snapshot for postings, corpus statistics and original evidence.
    if not db.in_transaction:
        db.execute("BEGIN")
    lexical=defaultdict(dict)
    tags=defaultdict(list)
    lengths={}
    df=Counter()
    terms=set(ranking.tokens(question,stop_words)) if mode=="hybrid" else legacy(question,stop_words)
    for row in postings(db,"hybrid" if mode=="hybrid" else "legacy",terms,shareable_only):
        i,term,weight,length=row
        lexical[i][term]=weight
        lengths[i]=length
        df[term]+=1
    if mode in ("concept","hybrid"):
        for row in postings(db,"concept",concepts(question),shareable_only):
            tags[row[0]].append(row[1])
            lengths[row[0]]=row[3]
    candidates=lexical.keys() | tags.keys()
    if not candidates:
        return []
    if mode=="hybrid":
        n,total=db.execute("SELECT COUNT(*),COALESCE(SUM(d.length),0) FROM search_docs d JOIN evidence e ON e.id=d.evidence_id WHERE "+ELIGIBLE,(int(shareable_only),)).fetchone()
        avg=max(1,total/n)
        idf={t:math.log1p((n-df[t]+0.5)/(df[t]+0.5)) for t in terms}
    ranked=[]
    for i in candidates:
        matches=sorted(lexical[i])
        matched=sorted(tags[i])
        if mode=="hybrid":
            counts=lexical[i]
            bm25=sum(idf[t]*(counts[t]*2.2)/(counts[t]+1.2*(0.25+0.75*lengths[i]/avg)) for t in matches)
            boost=0.75*len(matched)
            score=round(bm25+boost,10)
            fields={"score":score,"lexical_score":len(matches),"matched_concepts":matched,
                    "ranking_version":ranking.VERSION,"ranking_explanation":{"bm25":round(bm25,10),"concept_boost":round(boost,10),
                    "matched_terms":matches,"eligible_corpus_size":n}}
        else:
            weight=sum(lexical[i].values())
            score=weight+len(matched)
            fields={"score":score,"lexical_score":weight,"matched_concepts":matched}
        ranked.append((i,fields))
    result=[]
    for i,fields in sorted(ranked,key=lambda pair:(-pair[1]["score"],pair[0]))[:5]:
        row=db.execute("SELECT * FROM evidence e WHERE e.id=? AND "+ELIGIBLE,(i,int(shareable_only))).fetchone()
        if row is not None:
            result.append({**dict(row),**fields})
    return result
