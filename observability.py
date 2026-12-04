"""Bounded process-local aggregate request metrics. No payloads or identities."""
from threading import Lock
from time import monotonic

class Metrics:
    def __init__(self):
        self.lock=Lock()
        self.started=monotonic()
        self.rows={}

    def record(self,method,route,status,elapsed):
        key=(method,route,str(status//100)+"xx")
        with self.lock:
            row=self.rows.setdefault(key,{"count":0,"total_ms":0.0,"max_ms":0.0})
            row["count"]+=1
            row["total_ms"]+=elapsed
            row["max_ms"]=max(row["max_ms"],elapsed)

    def snapshot(self):
        with self.lock:
            rows=[{"method":method,"route":route,"status_class":status,
                   "count":r["count"],"mean_ms":round(r["total_ms"]/r["count"],3),
                   "max_ms":round(r["max_ms"],3)}
                  for (method,route,status),r in sorted(self.rows.items())]
        return {"uptime_seconds":round(monotonic()-self.started,3),
                "requests":sum(r["count"] for r in rows),"series":rows,
                "limitations":"Process-local aggregates reset on restart. Timing covers request handling through response serialization, not network delivery. Current metrics request is excluded from its own snapshot."}
