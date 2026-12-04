"""Synthetic local benchmark. Reports observations, not production SLOs."""
import argparse
import json
import tempfile
from contextlib import closing
from pathlib import Path
from statistics import median
from time import perf_counter
import app

def benchmark(documents,rounds):
    with tempfile.TemporaryDirectory() as directory:
        path=Path(directory)/"synthetic.db"
        app.init(path)
        with closing(app.connect(path)) as db,db:
            for i in range(documents):
                topic=("Discovery browsing" if i%97==0 else "Playback buffering" if i%37==0 else "Synthetic archive")
                app.evidence(db,{"title":topic,"source":"synthetic://"+str(i),
                    "body":("Fictional research note "+str(i)+" ")*20+("findability" if i%97==0 else "neutral material")})
        queries=("findability","buffering","synthetic archive","no-match-zzzz")
        results={}
        with closing(app.connect(path)) as db:
            for mode in ("lexical","concept","hybrid"):
                for q in queries:
                    if app.retrieve(db,q,mode=mode)!=app.retrieve_scan(db,q,mode=mode):
                        raise RuntimeError("Index parity failure: "+mode)
                samples={"indexed":[],"scan":[]}
                for _ in range(rounds):
                    for q in queries:
                        for name,fn in (("indexed",app.retrieve),("scan",app.retrieve_scan)):
                            start=perf_counter()
                            fn(db,q,mode=mode)
                            samples[name].append((perf_counter()-start)*1000)
                results[mode]={name:{"median_ms":round(median(values),3),"max_ms":round(max(values),3)}
                               for name,values in samples.items()}
        return {"documents":documents,"rounds":rounds,"queries_per_round":len(queries),"parity":"passed",
                "timing":results,"limitations":"Synthetic warm local SQLite queries; no concurrent load, external calls or production latency guarantee."}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--documents",type=int,default=1000)
    p.add_argument("--rounds",type=int,default=5)
    args=p.parse_args()
    if not 1<=args.documents<=10000 or not 1<=args.rounds<=20:
        p.error("documents must be 1–10000 and rounds 1–20")
    print(json.dumps(benchmark(args.documents,args.rounds),indent=2))
