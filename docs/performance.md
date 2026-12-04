# Search infrastructure and performance (v1.8)

The local reference system uses per-workspace SQLite postings for legacy lexical weights, Unicode hybrid token frequencies and controlled concepts. Document lengths support the existing BM25 calculation. Each evidence insert, including demo/import/exchange, updates postings transactionally. Migration backfills old evidence and indexes record kinds and lifecycle filters. The current API does not modify source text.

Retrieval matches query terms in batches of at most 400 SQL parameters, joins current active evidence and external-sharing policy, ranks candidates using unchanged formulas, then reads only the selected original evidence rows. Hybrid corpus length/count and term frequencies use the same eligible snapshot. Broad queries can still visit many postings and hybrid metadata. No vector index, external service or shared tenant statistics.

GET /api/search-index reports counts and coverage parity (admin only). POST /api/search-index with {"confirm_rebuild":true} rebuilds derived tables atomically and audits the operation. It can block writes and consume disk/CPU; back up first and use a maintenance window. No automatic scheduler. A matching document count does not guarantee postings are correct. Direct database writes are unsupported; rebuild after authorized offline maintenance. Backup verification checks schema, foreign keys and coverage. Older snapshots must migrate before verification with v1.8.

Run from the repository root:
    python benchmark_search.py --documents 1000 --rounds 5

The benchmark uses a temporary synthetic workspace, compares exact result objects with the prior scan implementation, and reports median and max local query time by mode. CI uses 300 documents and 3 rounds and fails on parity mismatch, not on arbitrary timing thresholds. Timing varies with machine, cache, corpus and query selectivity. This is not a throughput, load, concurrency or production benchmark. Additional work includes representative corpus evaluation, p95/p99 latency, workload quotas, load tests, index sizing, disk budgets and independent production validation.
