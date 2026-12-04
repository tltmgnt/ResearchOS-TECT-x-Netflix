# Knowledge model (v0.3)

## Retrieval

The default lexical rank is unchanged. Opt in with {"question":"findability","retrieval_mode":"concept"} on POST /api/search or /api/briefs. Concept mode adds one point per shared controlled concept to lexical overlap. Aliases are phrase-matched with normalized word boundaries; results include lexical_score and matched_concepts. Retrieval remains limited to five records, with ID as deterministic tie-breaker. Source excerpts use the selected retrieval mode to select a sentence. External brief mode still restricts retrieval to shareable records.

Vocabulary in knowledge.py covers discovery, playback, experimentation, personalization, accessibility, retention and research. Terms indicate associations rather than strict synonyms. Limitations: English-only, ambiguous terminology, no negation reasoning, no learned vectors, no multilingual or general semantic coverage. Evaluate with labeled, authorized corpora before pilot use.

## Graph

GET /api/graph returns nodes and edges. IDs are namespaced: evidence:<id>, record:<id>, topic:<name>. Reference edges run from a brief, experiment or decision to its evidence. Topic edges run from evidence to a vocabulary topic. The graph includes the latest 100 evidence and 100 records and any older evidence referenced by those records. It is derived on read; no migration or graph server needed. It is not a complete workspace export, and topic links do not establish truth or causation.

## Pilot evaluation

Use labeled search queries and relevant evidence IDs to measure precision@5, recall@5 and no-match accuracy; compare lexical and concept modes on the same held-out corpus. Inspect graph reference integrity and topic false positives. Synthetic regression tests demonstrate mechanics only, not real-world quality.
