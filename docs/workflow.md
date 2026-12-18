# Workflow

## End-to-end support flow

```mermaid
sequenceDiagram
    participant App as Integrated application
    participant GW as API Gateway
    participant Q as Redis/Celery (or inline runner)
    participant O as Orchestrator
    participant AG as Agent pipeline
    participant VS as Vector store
    participant LLM as AI provider
    participant DB as PostgreSQL

    App->>GW: POST /support/investigate (X-API-Key, problem, error, logs)
    GW->>GW: validate key, rate limit, redact secrets, generate request_id
    GW->>DB: store Investigation (idempotent on request_id)
    GW-->>App: 202 {investigation_id, stages}
    GW->>Q: dispatch task
    Q->>O: run investigation
    O->>AG: stage 1-2 classify + app context
    AG->>VS: stage 3 retrieve (app-namespaced)
    VS-->>AG: top-k chunks with scores
    AG->>AG: stage 4 analyze logs (verbatim findings only)
    AG->>LLM: stage 5-6 analysis + root cause (redacted, isolated prompts)
    AG->>AG: stage 7 plan + flag destructive steps
    AG->>LLM: stage 8 verify grounding, adjust confidence
    O->>DB: persist result + step-by-step progress
    App->>GW: GET /investigations/{id}/result
    GW-->>App: structured result (facts vs hypotheses, evidence, confidence)
```

## Investigation stages (user-visible)

1. Request received
2. Application validated
3. Problem classified (category + severity)
4. Knowledge retrieved (RAG, application-scoped)
5. Logs analyzed (deterministic, evidence-preserving)
6. Root cause investigated
7. Solution generated (plan + prevention)
8. Verification completed (grounding check, confidence adjustment)

## Document ingestion flow

Upload → file validation (extension, size, emptiness) → text extraction
(PDF/DOCX/XLSX/CSV/HTML/TXT/MD, page-aware) → cleaning → chunking
(size-bounded with overlap, provenance preserved) → embedding → vector
storage (per-application namespace) → retrieval index ready.

## Idempotency and retries

- Clients may pass `request_id`; replays return the same investigation
  (`idempotent_replay: true`). Reusing another application's `request_id` → 409.
- Celery tasks retry up to `INVESTIGATION_MAX_RETRIES` with a 10 s delay;
  soft/hard time limits are 270/300 s.
- If Redis is unreachable the API transparently runs the work on an inline
  thread pool (single-node demo mode).
