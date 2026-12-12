# Architecture and authority boundaries

```mermaid
flowchart LR
    U[Human investigator] --> R[React + RTK Query]
    R --> F[FastAPI validation and workflow gates]
    F --> P[(PostgreSQL)]
    F --> L[LangGraph stages]
    L --> G[Groq structured JSON]
    G --> V[Schema, citation and review-policy validation]
    V --> F
    F --> A[Transactional audit events]
    A --> P
```

## Data and AI

Text PDFs, plain text and email become case-scoped passages and evidence assessments. The server stores source hashes, passage IDs and line/page locators. Models receive excerpts and IDs, never database credentials or tools for external actions.

Live intake validation rejects schema-shaped output, checks citation identity, withholds uncited fields, verifies literal names/identifiers against the cited text, and replaces unverifiable narrative paraphrases with source excerpts. Mechanical grounding checks do not prove semantic entailment; the human still reviews the draft.

RCA proposals expose at most five why steps and six-category fishbone hypotheses. Only the evidence-checking confirmation endpoint can grant confirmed/primary status. Evidence changes flag hypotheses for re-review. Intake changes invalidate prior review and reset CAPA review state while retaining historical audit events.

CAPA uses reviewed causes. Inconclusive investigations may receive containment/verification proposals only; unsupported permanent fixes are withheld or rejected. Owners and dates are human assignments. Implementation evidence is required for completion. Failed effectiveness blocks closure.

## Workflow

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> IN_INVESTIGATION: confirm intake
    IN_INVESTIGATION --> RCA_REVIEWED: reviewed conclusion
    RCA_REVIEWED --> CAPA_APPROVED: assigned owners and dates
    CAPA_APPROVED --> CLOSED: verified actions and PASS
    CLOSED --> DRAFT: reopen intake with rationale
    CLOSED --> IN_INVESTIGATION: reopen RCA with rationale
```

Dedicated cause confirmation also sets RCA_REVIEWED after evidence and rationale checks. An explicitly inconclusive investigation stays open. Explicit no-CAPA rationales are supported. There is no AI approval or administrative DRAFT-to-CLOSED shortcut.

## Reliability

PostgreSQL stores cases, intake, source passages, assessments, hypotheses, evidence links, CAPA actions, AI runs and events. Alembic owns the schema; API startup does not create tables before migrations. Compose migrates and seeds before serving requests.

PostgreSQL `SELECT FOR UPDATE` serializes writes to each case. Successful writes advance its revision; `If-Match` lets API clients reject stale writes. Case/stage-scoped `Idempotency-Key` replays AI requests and rejects key reuse with different request content. Locks currently remain held through bounded provider calls, favoring consistency over throughput for this single-user prototype.

Live generation has a timeout and at most one application retry, with SDK retries disabled. HTTP/schema/grounding failure becomes a persisted FAILED AI run and audit event; the API returns an actionable 503. Raw provider exception bodies are not exposed. Saved investigation content remains available for manual continuation.

The offline helper is selected only with no key and labeled `deterministic-mock-v1`. It uses explicit source text and generic investigation checks, not fabricated incident facts. It never hides a failed live call.

## Limits

Loopback-only, single-user prototype. CORS is an allowlist, not authentication. Audit events are transactional application records, not externally tamper-proof storage. Revision headers are opt-in; the browser is not a concurrent editing system. No identity/role management, validated electronic signatures or GMP validation is provided. The synthetic evaluation does not establish clinical, regulatory or production suitability.
