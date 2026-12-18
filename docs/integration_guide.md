# Integration Guide

How to connect *any* application to the Universal AI Support System.

## 1. Register your application

Dashboard → **Applications → Register application** (or
`POST /api/v1/applications` with a dashboard JWT). Then open the application
page → **Generate key**. Copy the `uais_…` key immediately — it is shown once
and stored only as a hash.

## 2. Upload documentation

Upload PDF/DOCX/TXT/MD/CSV/HTML/XLSX runbooks, manuals and known-issue lists
via the dashboard (**Knowledge Base**) or the API. Documents are chunked,
embedded and indexed **per application**; retrieval never crosses applications.

## 3. Submit problems

### Python SDK

```bash
pip install -e sdk/python
```

```python
from uni_support import UniSupport

uais = UniSupport(
    base_url="http://localhost:8000/api/v1",
    api_key="uais_...",          # store in a secret manager, not in code
)

ticket = uais.investigate(
    problem="Payment failing at checkout since 10:00",
    error_message="PaymentGatewayException: charge declined (500)",
    logs=open("app.log").read()[-20000:],
    environment_info={"service": "checkout", "version": "2.4.1"},
    priority="high",
)

result = uais.wait_for_result(ticket["investigation_id"])
print(result["root_cause"])
for step in result["solution_steps"]:
    print("-", step)
```

### JavaScript/TypeScript SDK

```ts
import { UniSupport } from './sdk/javascript/src'

const uais = new UniSupport('http://localhost:8000/api/v1', process.env.UAIS_API_KEY!)
const ticket = await uais.investigate({ problem: 'Student login fails for SSO users', priority: 'high' })
const result = await uais.waitForResult(ticket.investigation_id)
```

### Plain REST

```bash
curl -X POST http://localhost:8000/api/v1/support/investigate \
  -H "X-API-Key: uais_..." -H "Content-Type: application/json" \
  -d '{"problem": "describe the failure (min 10 chars)",
       "error_message": "...", "logs": "...", "request_id": "your-unique-id"}'
```

Poll `GET /support/investigations/{id}` (the `steps` array mirrors the 8
stages) until `status == "completed"`, then fetch
`GET /support/investigations/{id}/result`.

## 4. Interpret the result

- `facts` are grounded in your logs/evidence; `hypotheses` are not verified —
  treat them as leads.
- `evidence[]` cites the exact document/page and relevance score of each
  supporting excerpt.
- `confidence` < ~0.5 or non-empty `missing_information` → send more logs and
  resubmit with the same `request_id`-less new request, or add documentation.
- `requires_authorization: true` → the plan includes system-modifying actions;
  a human must approve them. The system never executes anything itself.
- `mode: "mock"` → no LLM credentials are configured; results are rule-based
  demo output, not live AI.

## 5. Close the loop

Send feedback so analytics can track quality:

```python
uais.send_feedback(ticket["investigation_id"], rating=4, resolution_worked=True)
```

## 6. Where to run what

- Backend: `cd backend && uvicorn app.main:app --port 8000`
- Dashboard: `cd frontend && npm run dev` (http://localhost:5173, proxies `/api`)
- Sample incidents: `python infrastructure/scripts/run_samples.py`
- Full stack: `docker compose up --build` (dashboard on http://localhost:8080)

**Security:** keep API keys in env/secrets; the backend redacts secret-like
strings from anything it logs or sends to a model, and treats your logs as
untrusted input.
