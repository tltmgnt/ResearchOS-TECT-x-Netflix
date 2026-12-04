"""Bounded, deterministic research-role pipeline; no autonomous agents or network."""
from hashlib import sha256

PIPELINE_VERSION = "1.0"

def collect(question, mode, hits, excerpt):
    return [{"id":h["id"], "title":h["title"], "source":h["source"],
             "excerpt":excerpt(h["body"],question,mode),
             "sha256":sha256(h["body"].encode("utf-8")).hexdigest(),
             "score":h["score"],"matched_concepts":h["matched_concepts"],
             **({"ranking_explanation":h["ranking_explanation"],"ranking_version":h["ranking_version"]} if "ranking_explanation" in h else {})}
            for h in hits]

def critique(evidence, hits):
    gaps = ["Retrieved excerpts are partial; assess full sources and competing evidence.",
            "No independent source verification, representativeness or causal inference was performed."]
    if not evidence:
        gaps.append("No evidence matched; refine the question or ingest relevant research.")
    if evidence and len({e["source"] for e in evidence}) < 2:
        gaps.append("Fewer than two distinct source identifiers; seek corroboration.")
    if evidence and not any(h["lexical_score"] for h in hits):
        gaps.append("Matches rely entirely on concept associations; check relevance manually.")
    return gaps

def research_packet(question,mode,hits,excerpt):
    sources=collect(question,mode,hits,excerpt)
    gaps=critique(sources,hits)
    ready=bool(sources)
    return {"question":question,"retrieval_mode":mode,"pipeline_version":PIPELINE_VERSION,
            "status":"awaiting_review" if ready else "blocked_no_evidence",
            "evidence_ids":[e["id"] for e in sources],"evidence":sources,
            "stages":[
                {"role":"retriever","status":"complete","output":{"retrieved":len(sources)}},
                {"role":"synthesizer","status":"complete" if ready else "skipped",
                 "output":{"observations":[{"evidence_id":e["id"],"quote":e["excerpt"]} for e in sources]}},
                {"role":"critic","status":"complete","output":{"limitations":gaps}},
                {"role":"planner","status":"complete","output":{"next_steps":[
                    "Inspect original sources and assess relevance.",
                    "Identify missing or contradictory evidence.",
                    "Record a human review before relying on this packet."] if ready else [
                    "Ingest relevant evidence or revise the research question."]}}
            ],
            "limitations":"Deterministic role pipeline, not independent AI agents. No recommendations are executed or business decisions approved."}
