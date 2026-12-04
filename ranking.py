"""Offline hybrid BM25 and controlled-vocabulary ranking.

Corpus statistics are computed only over eligible evidence in this workspace.
No embedding provider, network access, or persisted index.
"""
from collections import Counter
import math
import re
import unicodedata
from knowledge import semantic_score

VERSION="bm25-concept-v1"

def tokens(text,stop_words):
    normalized=unicodedata.normalize("NFKC",text).casefold()
    return [t for t in re.findall(r"[^\W_]+",normalized,flags=re.UNICODE) if t not in stop_words]

def rank(rows,question,stop_words,limit=5):
    query=set(tokens(question,stop_words))
    docs=[]
    frequencies=Counter()
    for row in rows:
        item=dict(row)
        words=tokens(item["title"],stop_words)*2+tokens(item["body"],stop_words)
        counts=Counter(words)
        frequencies.update(counts.keys() & query)
        docs.append((item,counts,len(words)))
    if not docs:
        return []
    n=len(docs)
    avg=max(1,sum(length for _,_,length in docs)/n)
    idf={t:math.log1p((n-frequencies[t]+0.5)/(frequencies[t]+0.5)) for t in query}
    result=[]
    for item,counts,length in docs:
        matches=sorted(query & counts.keys())
        bm25=sum(idf[t]*(counts[t]*2.2)/(counts[t]+1.2*(0.25+0.75*length/avg)) for t in matches)
        concepts=semantic_score(question,item["title"]+" "+item["body"])
        concept_boost=0.75*len(concepts)
        score=bm25+concept_boost
        if score>0:
            item.update(score=round(score,10),lexical_score=len(matches),matched_concepts=concepts,
                        ranking_version=VERSION,ranking_explanation={"bm25":round(bm25,10),
                        "concept_boost":round(concept_boost,10),"matched_terms":matches,
                        "eligible_corpus_size":n})
            result.append(item)
    return sorted(result,key=lambda item:(-item["score"],item["id"]))[:limit]

def passage_score(question,passage,stop_words):
    query=set(tokens(question,stop_words))
    overlap=len(query & set(tokens(passage,stop_words)))
    return overlap+0.75*len(semantic_score(question,passage))
