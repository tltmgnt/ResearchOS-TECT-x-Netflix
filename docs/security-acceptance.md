# Security acceptance and threat model (v1.9)

Scope: independent local reference platform. No Netflix access, affiliation, certification or approval is implied.

| Threat | Implemented mitigation | Residual risk |
|---|---|---|
| Cross-workspace disclosure | Credential-bound database routing, separate DBs | Shared runtime/OS identity; host compromise affects all |
| Unauthorized write/export | Deny-by-default roles, lifecycle rules, consent | Static tokens, broad human-role reads, historical exports |
| Ambiguous HTTP framing | Reject duplicate authorization/content-length/content-type/host, transfer/content encoding and Expect; close response connection | Stdlib parser not an internet-grade proxy; upstream validation still required |
| Ambiguous/malformed JSON | Strict UTF-8, duplicate key rejection, finite numbers, bounded integer length, depth and node limits | Resource use before structural validation; no complete schema for every route |
| Resource exhaustion | Worker limit, socket inactivity timeout, authenticated principal budget | Public/invalid-auth traffic, broad queries, shared workers, no total deadline |
| Model egress and malicious response | Fixed certificate-validated HTTPS endpoint, redirects/proxies disabled, bounded response, shareable sources and explicit consent | Provider retention, prompt injection, misleading claims, unverified live transport |
| Audit tampering / data loss | Application audit events, verified snapshots | No immutable external log or cryptographic authenticity; plaintext data |
| Browser injection | Text-based rendering, restrictive CSP, frame denial, no-store | No independent browser penetration test, extensions and local compromise |

## Reproducible local checks

Run:
    python -m unittest discover -s tests -v
    python validate_release.py
    python benchmark_search.py --documents 300 --rounds 3
    node --check web/app.js

CI also builds a container and checks readiness/persistence. Tests include malformed and duplicate JSON, invalid Unicode, ambiguous framing, denial without evidence mutation, principal budget isolation and refill, sensitive route authorization, mocked model transport size and redirect behavior. Existing tests cover cross-workspace isolation, consent, lifecycle, claim review, checksum validation, and recovery.

## Acceptance decision

For a reference release require successful CI on the exact commit, review the threat model and known limitations, and verify no real data or secrets are present. These are engineering checks, not a security certificate. For an authorized enterprise pilot require separate documented security, privacy and legal approvals; data classification and retention policy; actual identity integration; independent penetration and AI red-team evaluation; validated source contracts; incident response and recovery drills; TLS and managed secrets; measurable latency/error budgets; and a controlled test environment. Production authorization remains an external human decision.

Budgets use monotonic time and fixed configured principal keys, 120 requests/minute and burst 120, per process. Valid authenticated attempts count even when role or route is denied. Invalid credentials and public probes do not count. A 429 is retryable after a delay; do not blindly retry mutations after ambiguous responses. No public exposure is supported.
