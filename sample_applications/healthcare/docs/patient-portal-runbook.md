# Healthcare Patient Portal Runbook (SampleCare)

## Report loading

Patient reports are fetched from `records-service` → `document-store` (S3-backed).
Typical latency budget: 2 seconds.

### Symptom: patient report not loading
1. `RecordsTimeoutException` — document-store did not respond within 2s.
   Cause: S3 throttling or expired `DOCUMENT_STORE_ROLE` credentials.
2. `RecordAccessDeniedError` — the patient's consent flag blocks access.
   Expected behavior: the portal must show a consent-required message.
3. Blank report with HTTP 502 — records-service upstream version mismatch
   after a deploy; check the last release for response schema changes.

## Compliance notes

- Never log patient identifiers (MRN, name, DOB). Logs must stay PHI-free.
- All access is audit-logged; failed access attempts are retained for 7 years.
