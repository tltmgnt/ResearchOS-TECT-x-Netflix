"""Pre-registered sandbox acceptance criteria and independent review records."""
import json
import math
from identity import ACTOR

METRICS=("precision_at_5","recall_at_5","no_match_accuracy")
CHECKS=("authorized_data","security_review","recovery_drill","source_review")
MODES=("lexical","concept","hybrid")

def text(data,key,limit=2000):
    value=data.get(key)
    if not isinstance(value,str) or not value.strip() or len(value)>limit:
        raise ValueError("Invalid "+key)
    return value.strip()

def fraction(value):
    return type(value) in (int,float) and math.isfinite(value) and 0<=value<=1

def record(db,record_id,kind):
    if type(record_id) is not int or not 1<=record_id<10**18:
        raise ValueError("Invalid "+kind+" ID")
    row=db.execute("SELECT id,payload FROM records WHERE id=? AND kind=?",(record_id,kind)).fetchone()
    if row is None:
        raise ValueError("Unknown "+kind+" ID")
    return json.loads(row["payload"])

def plan(data):
    thresholds=data.get("thresholds")
    if not isinstance(thresholds,dict) or set(thresholds)!=set(METRICS) or not all(fraction(v) for v in thresholds.values()):
        raise ValueError("Provide all three thresholds as fractions from 0 to 1")
    minimum=data.get("minimum_cases")
    if type(minimum) is not int or not 2<=minimum<=50:
        raise ValueError("minimum_cases must be 2–50")
    mode=data.get("mode")
    if mode not in MODES:
        raise ValueError("Invalid retrieval mode")
    return {"title":text(data,"title",200),"scope":text(data,"scope"),"mode":mode,
            "thresholds":thresholds,"minimum_cases":minimum,"actor":ACTOR.get(),
            "status":"planned","limitations":"Sandbox criteria only; not organizational approval."}

def assess(db,data,linked_ids):
    plan_id=data.get("plan_id")
    evaluation_id=data.get("evaluation_id")
    p=record(db,plan_id,"pilot_plan")
    e=record(db,evaluation_id,"evaluation")
    if evaluation_id<=plan_id:
        raise ValueError("Evaluation must be recorded after the plan")
    if p["actor"]==ACTOR.get():
        raise ValueError("Assessment requires a different named principal from the planner")
    if db.execute("SELECT 1 FROM records WHERE kind='pilot_assessment' AND json_extract(payload,'$.plan_id')=?",(plan_id,)).fetchone():
        raise ValueError("Plan already assessed; register a new plan for another round")
    checks=data.get("checks")
    if not isinstance(checks,dict) or set(checks)!=set(CHECKS) or any(type(v) is not bool for v in checks.values()):
        raise ValueError("Provide all four checklist attestations as booleans")
    if p["mode"] not in e["modes"]:
        raise ValueError("Evaluation does not contain the registered retrieval mode")
    summary=e["modes"][p["mode"]]["summary"]
    gates=[{"name":key,"actual":summary[key],"minimum":p["thresholds"][key],
            "pass":summary[key] is not None and summary[key]>=p["thresholds"][key]} for key in METRICS]
    gates.append({"name":"minimum_cases","actual":e["case_count"],"minimum":p["minimum_cases"],
                  "pass":e["case_count"]>=p["minimum_cases"]})
    gates.extend({"name":key,"pass":value,"type":"reviewer_attestation"} for key,value in checks.items())
    outcome=data.get("outcome")
    if outcome not in ("recommend_sandbox","revise","reject"):
        raise ValueError("Invalid assessment outcome")
    if outcome=="recommend_sandbox" and not all(g["pass"] for g in gates):
        raise ValueError("Cannot recommend sandbox continuation with unmet gates")
    baseline=data.get("baseline_minutes")
    observed=data.get("observed_minutes")
    if any(type(v) not in (int,float) or not math.isfinite(v) or not 0<v<=1e6 for v in (baseline,observed)):
        raise ValueError("Provide positive baseline and observed minutes")
    return {"title":"Sandbox assessment: "+p["title"],"plan_id":plan_id,"evaluation_id":evaluation_id,
            "actor":ACTOR.get(),"outcome":outcome,"gates":gates,"rationale":text(data,"rationale"),
            "evidence_ids":linked_ids(db,data),"time_comparison":{"baseline_minutes":baseline,"observed_minutes":observed,
            "difference_minutes":baseline-observed,"relative_reduction":(baseline-observed)/baseline,
            "method":text(data,"measurement_method")},
            "limitations":"Reviewer attestations and time observations are caller-supplied, not independently verified. No causality, ROI, Netflix approval or production authorization."}
