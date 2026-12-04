"""Evidence-linked strategic portfolio; scores are subjective planning aids."""
import json
import math
from datetime import date,datetime,timezone
from identity import ACTOR

VERSION="portfolio-v1"
CRITERIA=("alignment","impact","evidence_strength","feasibility")
WEIGHTS={"alignment":30,"impact":30,"evidence_strength":25,"feasibility":15}
RECORD_KINDS=("brief","workflow","review","grounded_draft","claim_review","experiment","ab_analysis","pilot_assessment","decision","evaluation")

def text(data,key,limit=2000):
    v=data.get(key)
    if not isinstance(v,str) or not v.strip() or len(v)>limit:
        raise ValueError("Invalid "+key)
    return v.strip()

def numeric(data,key):
    v=data.get(key)
    if type(v) not in (int,float) or abs(v)>1e12 or not math.isfinite(v):
        raise ValueError("Invalid "+key)
    return v

def day(data,key):
    v=data.get(key)
    if not isinstance(v,str) or date.fromisoformat(v).isoformat()!=v:
        raise ValueError("Invalid "+key+"; use YYYY-MM-DD")
    return v

def record(db,i,kind):
    if type(i) is not int or not 1<=i<10**18:
        raise ValueError("Invalid "+kind+" ID")
    row=db.execute("SELECT payload FROM records WHERE id=? AND kind=?",(i,kind)).fetchone()
    if row is None:
        raise ValueError("Unknown "+kind+" ID")
    return json.loads(row["payload"])

def objective(db,data,linked_ids):
    if set(data)!={"title","description","metric","unit","direction","baseline","target","baseline_on","target_on","evidence_ids"}:
        raise ValueError("Provide complete strategic objective fields")
    direction=data["direction"]
    baseline,target=numeric(data,"baseline"),numeric(data,"target")
    if direction not in ("higher","lower") or (target<=baseline if direction=="higher" else target>=baseline):
        raise ValueError("Target must improve on baseline in the chosen direction")
    start,end=day(data,"baseline_on"),day(data,"target_on")
    if start>end or start>datetime.now(timezone.utc).date().isoformat():
        raise ValueError("Invalid objective date order or future baseline")
    return {"title":text(data,"title",200),"description":text(data,"description"),
            "metric":text(data,"metric",200),"unit":text(data,"unit",100),"direction":direction,
            "baseline":baseline,"target":target,"baseline_on":start,"target_on":end,
            "actor":ACTOR.get(),"evidence_ids":linked_ids(db,data),
            "limitations":"User-supplied baseline and target; not independently validated."}

def observation(db,data,linked_ids):
    if set(data)!={"objective_id","observed_on","value","method","evidence_ids"}:
        raise ValueError("Provide complete observation fields")
    i=data["objective_id"]
    p=record(db,i,"strategic_objective")
    observed=day(data,"observed_on")
    if not p["baseline_on"]<=observed<=datetime.now(timezone.utc).date().isoformat():
        raise ValueError("Observation date must be between baseline and current UTC date")
    if db.execute("SELECT 1 FROM records WHERE kind='kpi_observation' AND json_extract(payload,'$.objective_id')=? AND json_extract(payload,'$.observed_on')=?",(i,observed)).fetchone():
        raise ValueError("An observation already exists for this objective and date")
    value=numeric(data,"value")
    progress=(value-p["baseline"])/(p["target"]-p["baseline"])
    return {"title":"KPI observation: "+p["title"],"objective_id":i,"observed_on":observed,
            "value":value,"unit":p["unit"],"progress_fraction":progress,"target_met":progress>=1,
            "method":text(data,"method"),"actor":ACTOR.get(),"evidence_ids":linked_ids(db,data),
            "limitations":"Descriptive target progress, not forecast, causal attribution or verified business performance."}

def initiative(db,data,linked_ids):
    if set(data)!={"objective_id","title","hypothesis","ratings","rationale","record_ids","evidence_ids"}:
        raise ValueError("Provide complete initiative fields")
    i=data["objective_id"]
    record(db,i,"strategic_objective")
    ratings=data["ratings"]
    if not isinstance(ratings,dict) or set(ratings)!=set(CRITERIA) or any(type(v) is not int or not 1<=v<=5 for v in ratings.values()):
        raise ValueError("Rate all four criteria using integers 1–5")
    ids=data["record_ids"]
    if not isinstance(ids,list) or not 1<=len(ids)<=20 or any(type(v) is not int or not 1<=v<10**18 for v in ids) or len(set(ids))!=len(ids):
        raise ValueError("Provide 1–20 unique related record IDs")
    refs=[]
    for rid in sorted(ids):
        row=db.execute("SELECT kind FROM records WHERE id=?",(rid,)).fetchone()
        if row is None or row["kind"] not in RECORD_KINDS:
            raise ValueError("Unsupported or unknown related record")
        refs.append({"id":rid,"kind":row["kind"]})
    return {"title":text(data,"title",200),"objective_id":i,"hypothesis":text(data,"hypothesis"),
            "ratings":ratings,"weights":WEIGHTS,"score":sum(ratings[k]*WEIGHTS[k] for k in CRITERIA)/5,
            "rationale":text(data,"rationale"),"related_records":refs,"evidence_ids":linked_ids(db,data),
            "actor":ACTOR.get(),"status":"awaiting_review","scoring_version":VERSION,
            "limitations":"Subjective weighted ratings are not measured impact, evidence quality or a rollout recommendation."}

def review(db,data):
    if set(data)!={"initiative_id","outcome","rationale"}:
        raise ValueError("Provide complete initiative review")
    i=data["initiative_id"]
    p=record(db,i,"strategic_initiative")
    if p["actor"]==ACTOR.get():
        raise ValueError("Review requires a different named principal")
    if db.execute("SELECT 1 FROM records WHERE kind='initiative_review' AND json_extract(payload,'$.initiative_id')=?",(i,)).fetchone():
        raise ValueError("Initiative already reviewed; register a new initiative for revision")
    outcome=data["outcome"]
    if outcome not in ("prioritize_for_research","defer","reject"):
        raise ValueError("Invalid initiative review outcome")
    return {"title":"Initiative review: "+p["title"],"initiative_id":i,"outcome":outcome,
            "actor":ACTOR.get(),"rationale":text(data,"rationale"),"evidence_ids":p["evidence_ids"],
            "limitations":"Research prioritization only; no product, financial or deployment approval."}

def portfolio(db):
    # Read all strategic records for accurate counts and latest observations, but bound response size.
    objectives={}
    observations={}
    initiatives={}
    reviews={}
    for row in db.execute("SELECT id,kind,payload FROM records WHERE kind IN ('strategic_objective','kpi_observation','strategic_initiative','initiative_review') ORDER BY id"):
        p=json.loads(row["payload"])
        i=row["id"]
        if row["kind"]=="strategic_objective":
            objectives[i]={"id":i,**p}
        elif row["kind"]=="kpi_observation":
            old=observations.get(p["objective_id"])
            if old is None or p["observed_on"]>old["observed_on"]:
                observations[p["objective_id"]]={"id":i,**p}
        elif row["kind"]=="strategic_initiative":
            initiatives[i]={"id":i,**p}
        else:
            reviews[p["initiative_id"]]={"id":i,**p}
    today=datetime.now(timezone.utc).date().isoformat()
    def summarize(o):
        obs=observations.get(o["id"])
        met=bool(obs and obs["target_met"])
        state=("target_met" if met else "overdue" if today>o["target_on"] else "in_progress" if obs else "no_observation")
        return {**o,"latest_observation":obs,"target_status":state}
    ranked=sorted(initiatives.values(),key=lambda p:(-p["score"],p["id"]))
    return {"scoring_version":VERSION,"as_of_utc_date":today,
            "counts":{"objectives":len(objectives),"initiatives":len(initiatives),"reviewed":len(reviews),
                      "objectives_with_observation":len(observations)},
            "objectives":[summarize(o) for o in list(objectives.values())[-100:][::-1]],
            "initiatives":[{**p,"review":reviews.get(p["id"])} for p in ranked[:100]],
            "truncated":len(objectives)>100 or len(initiatives)>100,
            "limitations":"Rankings use subjective scores across potentially different objectives. No automatic resource allocation or decision. Latest observation chosen by measurement date."}
