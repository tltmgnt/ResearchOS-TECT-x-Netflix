"""Fixed-horizon two-arm binary outcome analysis for authorized aggregate data.

One registered plan and one final analysis. No participant assignment or tracking.
"""
import json
import math
from statistics import NormalDist
from identity import ACTOR

METHOD_VERSION="binary-fixed-horizon-v1"
ATTESTATIONS=("randomized","independent_units","fixed_horizon_no_peeking","complete_outcomes")
PLAN_FIELDS={"title","hypothesis","metric","unit","direction","control_n","treatment_n","alpha","minimum_effect","evidence_ids"}
ANALYSIS_FIELDS={"plan_id","control_n","treatment_n","control_successes","treatment_successes","attestations","evidence_ids"}

def text(data,key,limit=200):
    v=data.get(key)
    if not isinstance(v,str) or not v.strip() or len(v)>limit:
        raise ValueError("Invalid "+key)
    return v.strip()

def integer(data,key,minimum,maximum):
    v=data.get(key)
    if type(v) is not int or not minimum<=v<=maximum:
        raise ValueError("Invalid "+key)
    return v

def fraction(data,key,minimum,maximum):
    v=data.get(key)
    if type(v) not in (int,float) or not minimum<=v<=maximum:
        raise ValueError("Invalid "+key)
    return float(v)

def plan(data,db,linked_ids):
    if set(data)!=PLAN_FIELDS:
        raise ValueError("Provide complete experiment plan fields")
    direction=data["direction"]
    if direction not in ("higher","lower"):
        raise ValueError("Direction must be higher or lower")
    return {"title":text(data,"title"),"hypothesis":text(data,"hypothesis",2000),
            "metric":text(data,"metric"),"unit":text(data,"unit"),"direction":direction,
            "control_n":integer(data,"control_n",1,10**9),"treatment_n":integer(data,"treatment_n",1,10**9),
            "alpha":fraction(data,"alpha",0.001,0.1),"minimum_effect":fraction(data,"minimum_effect",0,1),
            "evidence_ids":linked_ids(db,data),"actor":ACTOR.get(),"status":"registered",
            "method_version":METHOD_VERSION,
            "limitations":"Plan record precedes analysis in this workspace; no proof that data were unseen or sample sizes adequately powered."}

def wilson(successes,n,z):
    p=successes/n
    z2=z*z
    scale=1+z2/n
    center=(p+z2/(2*n))/scale
    radius=z*math.sqrt(p*(1-p)/n+z2/(4*n*n))/scale
    return max(0.0,center-radius),min(1.0,center+radius)

def binary_stats(control_successes,control_n,treatment_successes,treatment_n,alpha,
                 assumptions_met=True):
    """Pooled two-sided z test; Newcombe score interval for independent proportions."""
    pc=control_successes/control_n
    pt=treatment_successes/treatment_n
    delta=pt-pc
    pooled=(control_successes+treatment_successes)/(control_n+treatment_n)
    expected=[control_n*pooled,control_n*(1-pooled),treatment_n*pooled,treatment_n*(1-pooled)]
    reasons=[]
    if not assumptions_met:
        reasons.append("Design assumptions not all attested")
    if min(expected)<5:
        reasons.append("At least one pooled expected cell count is below five")
    z_stat=None
    p_value=None
    if not reasons:
        se=math.sqrt(pooled*(1-pooled)*(1/control_n+1/treatment_n))
        z_stat=delta/se
        p_value=math.erfc(abs(z_stat)/math.sqrt(2))
    interval=None
    # Wilson/Newcombe permits boundary rates, but still assumes independent samples.
    if assumptions_met:
        z=NormalDist().inv_cdf(1-alpha/2)
        lc,uc=wilson(control_successes,control_n,z)
        lt,ut=wilson(treatment_successes,treatment_n,z)
        interval=[max(-1.0,delta-math.hypot(pt-lt,uc-pc)),
                  min(1.0,delta+math.hypot(ut-pt,pc-lc))]
    return {"control_rate":pc,"treatment_rate":pt,"absolute_difference":delta,
            "relative_change":delta/pc if pc else None,"confidence_level":1-alpha,
            "difference_interval":interval,"interval_method":"Newcombe independent Wilson score",
            "z_statistic":z_stat,"p_value":p_value,"test_method":"two-sided pooled two-proportion z",
            "test_unavailable_reasons":reasons,"minimum_expected_cell":min(expected)}

def analyze(db,data,linked_ids):
    if set(data)!=ANALYSIS_FIELDS:
        raise ValueError("Provide complete final analysis fields")
    plan_id=integer(data,"plan_id",1,10**18-1)
    row=db.execute("SELECT payload FROM records WHERE id=? AND kind='ab_plan'",(plan_id,)).fetchone()
    if row is None:
        raise ValueError("Unknown experiment plan")
    if db.execute("SELECT 1 FROM records WHERE kind='ab_analysis' AND json_extract(payload,'$.plan_id')=?",(plan_id,)).fetchone():
        raise ValueError("Plan already analyzed; no repeated final tests")
    p=json.loads(row["payload"])
    nc=integer(data,"control_n",1,10**9)
    nt=integer(data,"treatment_n",1,10**9)
    if (nc,nt)!=(p["control_n"],p["treatment_n"]):
        raise ValueError("Final sample sizes must equal the registered fixed horizon")
    xc=integer(data,"control_successes",0,nc)
    xt=integer(data,"treatment_successes",0,nt)
    attest=data["attestations"]
    if not isinstance(attest,dict) or set(attest)!=set(ATTESTATIONS) or any(type(v) is not bool for v in attest.values()):
        raise ValueError("Provide all four design attestations as booleans")
    stats=binary_stats(xc,nc,xt,nt,p["alpha"],all(attest.values()))
    interval=stats["difference_interval"]
    favorable_lower=(interval[0] if p["direction"]=="higher" else -interval[1]) if interval else None
    observed_favorable=stats["absolute_difference"]*(1 if p["direction"]=="higher" else -1)
    significant=stats["p_value"] is not None and stats["p_value"]<=p["alpha"]
    signal="inference_unavailable" if stats["p_value"] is None else (
        "difference_detected" if significant else "difference_not_detected")
    # Keep significance and a practical effect criterion separate; never approve rollout.
    return {"title":"Final binary analysis: "+p["title"],"plan_id":plan_id,"actor":ACTOR.get(),
            "metric":p["metric"],"unit":p["unit"],"direction":p["direction"],"alpha":p["alpha"],
            "minimum_effect":p["minimum_effect"],"control_n":nc,"treatment_n":nt,
            "control_successes":xc,"treatment_successes":xt,"attestations":attest,
            "statistics":stats,"statistical_signal":signal,
            "observed_favorable_effect":observed_favorable,
            "practical_threshold_supported":None if stats["p_value"] is None else bool(
                significant and favorable_lower is not None and favorable_lower>0 and favorable_lower>=p["minimum_effect"]),
            "evidence_ids":linked_ids(db,data),"method_version":METHOD_VERSION,"status":"awaiting_human_interpretation",
            "limitations":"Conditional on unverified design attestations and aggregate counts. No multiple-test correction, sequential testing, guardrail assessment, causal validation or rollout authorization. Non-significance is not equivalence."}
