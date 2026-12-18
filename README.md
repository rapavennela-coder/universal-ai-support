# Universal AI Support System

A universal, API-first AI support engine: any application (e-commerce,
healthcare, banking, education, SaaS, CRM, …) can integrate with one REST API
and get an **investigation agent**, not a chatbot — it analyzes the reported
problem, retrieves grounded evidence from the application's own documentation,
analyzes logs, identifies the most probable root cause with a confidence
score, and produces an actionable, verified resolution plan.

## Highlights

- **Universal API** with per-application API keys (hashed, revocable, rate-limited, idempotent)
- **Multi-agent investigation pipeline** (8 agents) with live stage-by-stage progress
- **RAG knowledge base** per application: PDF/DOCX/TXT/MD/CSV/HTML/XLSX → chunked, embedded, isolated
- **Provider-independent AI**: Mistral, OpenAI-compatible, Gemini, or a clearly-labelled local mock — selected by env vars
- **Security by design**: JWT + RBAC, tenant isolation at the vector store, secret redaction, prompt-injection neutralization, authorization gating for destructive steps, audit log
- **Celery + Redis** background workers with an automatic inline fallback (no Redis needed for demos)
- **React + TypeScript dashboard**: overview, applications, keys, knowledge base, investigations with evidence, feedback, settings

## Quick start (no external services, demo AI mode)

```bash
# 1. Backend
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
# → http://localhost:8000/docs  (admin: see ADMIN_EMAIL/ADMIN_PASSWORD in .env.example)

# 2. Dashboard
cd frontend
npm install
npm run dev
# → http://localhost:5173  (sign in with the admin credentials)

# 3. Run the three sample applications end-to-end
cd ..
python infrastructure/scripts/run_samples.py
```

Demo mode: with no provider API key set, the system uses a rule-based
`MockProvider` and **labels every result MOCK** — the full pipeline
(validation → classification → RAG → log analysis → root cause → plan →
verification) is real; only the LLM reasoning is simulated.

## Quick start (full stack, Docker)

```bash
cp .env.example .env      # set SECRET_KEY and optionally provider keys
docker compose up --build
# backend  → http://localhost:8000
# dashboard → http://localhost:8080
# celery worker runs as a separate service
```

## Enabling live AI

Set in `.env` (any one provider) and restart:

```env
AI_PROVIDER=mistral      # or openai | gemini
MISTRAL_API_KEY=...      # or OPENAI_API_KEY / GEMINI_API_KEY
EMBEDDING_PROVIDER=provider   # or keep "hash"/"local" for offline embeddings
```

OpenAI-compatible endpoints (vLLM, Ollama, LM Studio) work via
`OPENAI_BASE_URL`. Optional extras: `pip install sentence-transformers` (local
embeddings), `pip install chromadb` then `VECTOR_STORE=chroma`.

## Repository layout

```
backend/        FastAPI app (api, agents, orchestrator, rag, ai, workers, tests)
frontend/       React + TypeScript + Tailwind dashboard
sdk/python      Python SDK (pip install -e sdk/python)
sdk/javascript  TypeScript SDK (zero-dependency)
sample_applications/  ecommerce / healthcare / education docs
infrastructure/ Dockerfiles, nginx, sample-runner script
docs/           architecture, workflow, api_reference, integration_guide
```

## Testing

```bash
cd backend
python -m pytest tests -q
```

41 unit + integration tests (registration, key security, uploads, chunking,
retrieval, **tenant isolation**, investigation workflow, idempotency, RBAC,
injection defense) run fully offline with the mock provider.

## Documentation

- [docs/architecture.md](docs/architecture.md) — components, diagrams, key decisions
- [docs/workflow.md](docs/workflow.md) — end-to-end sequence, stages, retries
- [docs/api_reference.md](docs/api_reference.md) — every endpoint
- [docs/integration_guide.md](docs/integration_guide.md) — integrate your app in 4 steps

## Security notes

Never commit `.env`. API keys are shown once and stored as keyed SHA-256
hashes. All external inputs (logs, problem text, documents) are treated as
untrusted: secrets are redacted and injection attempts are neutralized before
reaching a model. The system never executes actions against external systems;
plans that include such steps are flagged for explicit human authorization.
