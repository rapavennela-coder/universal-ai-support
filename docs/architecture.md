# Architecture

## System overview

```mermaid
flowchart LR
    subgraph Clients
        A[App A: E-commerce] -->|X-API-Key| GW
        B[App B: Healthcare] -->|X-API-Key| GW
        C[App C: Education] -->|X-API-Key| GW
        D[Dashboard React/TS] -->|JWT| GW
    end
    GW[Backend API Gateway — FastAPI]
    GW --> PG[(PostgreSQL)]
    GW --> R[(Redis)]
    GW --> W[Celery workers / inline runner]
    W --> ORCH[AI Orchestrator]
    subgraph Agent pipeline
        ORCH --> A1[Query Understanding]
        ORCH --> A2[App Context]
        ORCH --> A3[Document Retrieval RAG]
        ORCH --> A4[Log Analysis]
        ORCH --> A5[Investigation]
        ORCH --> A6[Root Cause]
        ORCH --> A7[Solution Planning]
        ORCH --> A8[Verification]
    end
    A3 --> VS[(Vector store: local JSON / Chroma)]
    A3 --> EMB[Embedder: provider / local / hash]
    A1 & A5 & A6 & A7 & A8 --> LLM[AI Provider: Mistral / OpenAI / Gemini / Mock]
    GW --> ING[Document ingestion: extract → clean → chunk → embed → index]
    ING --> VS
```

## Components

| Component | Technology | Responsibility |
|---|---|---|
| API Gateway | FastAPI | Validation, auth, rate limiting, request IDs, routing |
| Persistence | SQLAlchemy + PostgreSQL (SQLite in dev) | Applications, keys, investigations, documents, feedback, audit |
| Auth | JWT (dashboard), keyed SHA-256 API keys (apps) | Two separate principals: humans and integrated applications |
| Task queue | Celery + Redis, inline-thread fallback | Investigation and document-indexing jobs with retries/timeouts |
| AI layer | Provider adapters behind one interface | `generate_response`, `analyze_problem`, `classify_issue`, `generate_solution`, `verify_solution`, `generate_embedding` |
| RAG | Chunker + embedder + vector store | Per-application namespaced retrieval |
| Agents | 8 modular agents sharing `InvestigationState` | Multi-step investigation pipeline |
| Frontend | React + TypeScript + Tailwind + Recharts | Dashboard, investigation progress UI, key management |

## Key decisions

**Provider independence.** No agent imports a vendor SDK. `AIProvider`
(`app/ai/providers/base.py`) is the single seam; Mistral, any OpenAI-compatible
endpoint, Gemini REST, and a local rule-based `MockProvider` implement it.
When no credentials are configured the system falls back to mock mode and
labels every produced result `MOCK` — it never fakes a live result.

**Tenant isolation at the storage layer.** The vector store namespaces all
records by `application_id` (`{dir}/{application_id}.json` or one Chroma
collection per app). A query physically cannot read another application's
chunks; there is no shared index to leak from.

**Agents as pure functions of shared state.** Each agent reads and writes
`InvestigationState` and appends to a trace. Adding an agent is one line in
`default_pipeline()`; the orchestrator maps agents to the 8 user-visible
stages and persists step-by-step progress so the dashboard can show live
status.

**Untrusted data boundary.** Problem text, logs, stack traces and documents
are untrusted. Before anything reaches an LLM or a log file it passes through
`sanitize_untrusted()` / `redact_secrets()`: credentials are masked and
prompt-injection phrasings are neutralized.

**Honest confidence.** When no evidence was retrieved, root-cause confidence
is capped (0.5) and the fact is stated in the result. Destructive operations
detected in the plan (`drop`, `delete`, `migrate`, `restart`, …) set
`requires_authorization` and are never executed automatically — the system
executes no external actions at all.

**Chunking.** Size-bounded, overlap-carrying, structure-aware (paragraph →
sentence → hard split). Chunks keep `(document, page)` provenance, so every
answer can cite its source.

## Deployment topologies

- **Demo/local:** SQLite + inline thread workers (`uvicorn app.main:app`), no Redis needed.
- **Docker Compose:** PostgreSQL + Redis + backend + Celery worker + nginx-served frontend.
- **Production:** managed Postgres, Redis/ElastiCache, replicated workers; set
  `VECTOR_STORE=chroma`, `EMBEDDING_PROVIDER=provider|local`.
