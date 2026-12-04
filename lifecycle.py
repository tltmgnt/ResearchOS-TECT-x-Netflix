"""Evidence lifecycle policy. Archive is reversible, not deletion or access isolation."""
from datetime import date,datetime,timezone
from identity import ACTOR

COLUMNS={
    "classification":"TEXT NOT NULL DEFAULT 'internal'",
    "lifecycle":"TEXT NOT NULL DEFAULT 'active'",
    "retention_review_on":"TEXT",
    "preservation_hold":"INTEGER NOT NULL DEFAULT 0",
}
FIELDS=tuple(COLUMNS)+("shareable",)

def migrate(db):
    present={row["name"] for row in db.execute("PRAGMA table_info(evidence)")}
    for column,definition in COLUMNS.items():
        if column not in present:
            db.execute("ALTER TABLE evidence ADD COLUMN "+column+" "+definition)

def update(db,data):
    if set(data)!={"evidence_id","classification","lifecycle","retention_review_on","preservation_hold","shareable","reason"}:
        raise ValueError("Provide complete lifecycle policy and reason")
    i=data["evidence_id"]
    if type(i) is not int or not 1<=i<10**18:
        raise ValueError("Invalid evidence_id")
    reason=data["reason"]
    if not isinstance(reason,str) or not reason.strip() or len(reason)>2000:
        raise ValueError("Invalid policy reason")
    if data["classification"] not in ("internal","restricted"):
        raise ValueError("Invalid classification")
    if data["lifecycle"] not in ("active","archived"):
        raise ValueError("Invalid lifecycle")
    if any(type(data[k]) is not bool for k in ("preservation_hold","shareable")):
        raise ValueError("Hold and shareability must be booleans")
    due=data["retention_review_on"]
    if due is not None:
        if not isinstance(due,str) or date.fromisoformat(due).isoformat()!=due:
            raise ValueError("Use a calendar date YYYY-MM-DD or null")
    if data["shareable"] and (data["classification"]=="restricted" or data["lifecycle"]=="archived" or data["preservation_hold"]):
        raise ValueError("Restricted, archived or held evidence cannot be externally shareable")
    row=db.execute("SELECT * FROM evidence WHERE id=?",(i,)).fetchone()
    if row is None:
        raise ValueError("Unknown evidence ID")
    previous={k:row[k] for k in FIELDS}
    current={k:data[k] for k in FIELDS}
    for values in (previous,current):
        for key in ("preservation_hold","shareable"):
            values[key]=bool(values[key])
    db.execute("""UPDATE evidence SET classification=?,lifecycle=?,retention_review_on=?,
               preservation_hold=?,shareable=? WHERE id=?""",
               (current["classification"],current["lifecycle"],due,int(current["preservation_hold"]),int(current["shareable"]),i))
    return {"title":"Evidence lifecycle policy #"+str(i),"evidence_ids":[i],"actor":ACTOR.get(),
            "previous":previous,"current":current,"reason":reason.strip(),
            "limitations":"Policy change is prospective; existing excerpts, exports and backups are not erased."}

def report(db):
    today=datetime.now(timezone.utc).date().isoformat()
    counts=dict(db.execute("""SELECT lifecycle,COUNT(*) FROM evidence GROUP BY lifecycle""").fetchall())
    classification=dict(db.execute("SELECT classification,COUNT(*) FROM evidence GROUP BY classification").fetchall())
    predicate="retention_review_on IS NOT NULL AND retention_review_on<=?"
    due=db.execute("SELECT COUNT(*) FROM evidence WHERE "+predicate,(today,)).fetchone()[0]
    held=db.execute("SELECT COUNT(*) FROM evidence WHERE preservation_hold=1").fetchone()[0]
    rows=[dict(r) for r in db.execute("""SELECT id,title,classification,lifecycle,retention_review_on,preservation_hold,shareable
        FROM evidence WHERE """+predicate+" ORDER BY retention_review_on,id LIMIT 100",(today,))]
    return {"as_of_utc_date":today,"active":counts.get("active",0),"archived":counts.get("archived",0),
            "classification":classification,"preservation_holds":held,"review_due":due,
            "due_items":rows,"truncated":due>len(rows),
            "limitations":"Review dates are advisory. No automatic expiry or deletion. All workspace readers retain direct inspection and historical record access."}
