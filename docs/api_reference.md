# API Reference

Base URL: `http://localhost:8000/api/v1` (interactive docs at `/docs`).

Two authentication modes:

- **Dashboard users:** `Authorization: Bearer <JWT>` (from `POST /auth/login`).
- **Integrated applications:** `X-API-Key: uais_...` header.

Errors use `{"detail": "..."}` with proper status codes (401, 403, 404, 409,
413, 415, 422, 429, 500). List endpoints return `{items, total, page, page_size, pages}`.

## Auth

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/auth/login` | — | `{email, password}` → access/refresh tokens |
| POST | `/auth/refresh` | — | rotate tokens |
| GET | `/auth/me` | JWT | current user |
| GET | `/auth/mode` | — | `{demo_mode, provider}` |

## Applications & API keys

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/applications` | JWT (≥analyst) | register application; body: `{name, app_type, description?, environment?, integration_details?, rate_limit_rpm?}` |
| GET | `/applications` | JWT | paginated list |
| GET | `/applications/{id}` | JWT | detail incl. keys and counters |
| PATCH | `/applications/{id}` | JWT (≥analyst) | partial update |
| DELETE | `/applications/{id}` | JWT (admin) | delete app + its vector namespace |
| POST | `/applications/{id}/api-keys` | JWT (≥analyst) | **raw key returned once**; param `name` |
| GET | `/applications/{id}/api-keys` | JWT | key metadata (never raw keys) |
| DELETE | `/applications/{id}/api-keys/{key_id}` | JWT (≥analyst) | revoke |

## Support (the universal API)

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/support/investigate` | API key | submit problem: `{problem (10..8000 chars), error_message?, stack_trace?, logs?, environment_info?, metadata?, priority?, request_id?}` → `202 {investigation_id, request_id, status, stages[], mode}` |
| GET | `/support/investigations` | API key | this application's investigations |
| GET | `/support/investigations/{id}` | API key / JWT | status + 8 pipeline steps |
| GET | `/support/investigations/{id}/result` | API key / JWT | full result; `409` until completed |

Result shape:

```json
{
  "problem_summary": "…",
  "symptoms": ["…"],
  "root_cause": "…",
  "root_cause_confidence": 0.62,
  "facts": ["…verified…"],
  "hypotheses": ["…unverified…"],
  "evidence": [{"source": "payments-guide.md", "page": 1, "score": 0.41, "excerpt": "…"}],
  "investigation_steps": ["…"],
  "recommended_solution": "…",
  "solution_steps": ["…"],
  "verification_steps": ["…"],
  "prevention": ["…"],
  "missing_information": ["…"],
  "confidence": 0.58,
  "mode": "live | mock",
  "model_used": "mistral-large-latest",
  "requires_authorization": false,
  "authorized_actions": []
}
```

## Knowledge base

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/knowledge/upload` | API key **or** JWT + `?application_id=` | multipart `file`; accepted: pdf, docx, txt, md, csv, html, xlsx; ≤25 MB → `202` |
| GET | `/knowledge/documents` | API key **or** JWT | paginated; optional `application_id` |
| GET | `/knowledge/documents/{id}` | API key / JWT | one document + status |
| DELETE | `/knowledge/documents/{id}` | API key / JWT | removes doc and its vectors |

## Dashboard analytics / feedback

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/analytics/overview` | JWT | totals, averages, 7-day series, top categories, `demo_mode` |
| GET | `/investigations` | JWT | all investigations, filters `application_id`, `status_filter` |
| GET | `/investigations/{id}` | JWT | status view |
| POST | `/feedback` | API key / JWT | `{investigation_id, rating 1-5, resolution_worked?, comment?}` |
| GET | `/feedback` | JWT | feedback list |

## Misc

`GET /health` — liveness + `{demo_mode}`.

### Rate limiting

Per application, sliding 60 s window, `rate_limit_rpm` (default 30, configurable
per app). Exceeded → `429`.

### Idempotency

Pass `request_id` on `/support/investigate`. Replays return the original
investigation with `"idempotent_replay": true`. A `request_id` owned by another
application returns `409`.
