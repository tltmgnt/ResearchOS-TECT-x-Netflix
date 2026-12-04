"""Offline labeled retrieval evaluation. Labels are caller-supplied judgments."""
from statistics import mean

MODES = ("lexical","concept","hybrid")

def evaluate(db, data, retrieve):
    cases=data.get("cases")
    if not isinstance(cases,list) or not 1<=len(cases)<=50:
        raise ValueError("Provide 1–50 labeled cases")
    normalized=[]
    for case in cases:
        if not isinstance(case,dict) or set(case)!={"question","relevant_ids"}:
            raise ValueError("Each case requires question and relevant_ids")
        q=case["question"]
        ids=case["relevant_ids"]
        if not isinstance(q,str) or not q.strip() or len(q)>2000:
            raise ValueError("Invalid evaluation question")
        if not isinstance(ids,list) or len(ids)>100 or any(type(i) is not int or not 1<=i<10**18 for i in ids):
            raise ValueError("Invalid relevant_ids")
        if len(set(ids))!=len(ids):
            raise ValueError("Duplicate relevant ID")
        for i in ids:
            if db.execute("SELECT 1 FROM evidence WHERE id=?",(i,)).fetchone() is None:
                raise ValueError("Unknown relevant evidence ID")
        normalized.append((q.strip(),set(ids)))
    output={}
    for mode in MODES:
        rows=[]
        for q,relevant in normalized:
            retrieved=[h["id"] for h in retrieve(db,q,mode=mode)]
            hits=len(set(retrieved)&relevant)
            rr=next((1/rank for rank,i in enumerate(retrieved,1) if i in relevant),0.0)
            rows.append({"question":q,"relevant_ids":sorted(relevant),"retrieved_ids":retrieved,
                         "precision_at_5":hits/5 if relevant else None,
                         "recall_at_5":hits/len(relevant) if relevant else None,
                         "reciprocal_rank":rr if relevant else None,
                         "correct_no_match":not retrieved if not relevant else None})
        positive=[r for r in rows if r["relevant_ids"]]
        negative=[r for r in rows if not r["relevant_ids"]]
        output[mode]={"cases":rows,"summary":{
            "positive_cases":len(positive),"no_match_cases":len(negative),
            "precision_at_5":mean(r["precision_at_5"] for r in positive) if positive else None,
            "recall_at_5":mean(r["recall_at_5"] for r in positive) if positive else None,
            "mrr_at_5":mean(r["reciprocal_rank"] for r in positive) if positive else None,
            "no_match_accuracy":mean(r["correct_no_match"] for r in negative) if negative else None}}
    return {"title":"Labeled retrieval evaluation","evaluation_version":"1.1","case_count":len(cases),
            "evidence_count":db.execute("SELECT COUNT(*) FROM evidence").fetchone()[0],
            "evidence_ids":sorted(set().union(*(ids for _,ids in normalized))),
            "modes":output,"limitations":"Caller-supplied relevance labels; not independent validation or model factuality assessment. Precision uses a fixed denominator of five. Empty label sets are evaluated separately."}
