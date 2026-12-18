# Education LMS Login & Enrollment Guide (CampusLearn)

## Student authentication

Students authenticate through the institutional identity provider (SAML).
Sessions last 8 hours; refresh tokens 7 days.

### Symptom: student login failure
1. `InvalidSAMLResponse` — the IdP certificate was rotated but the SP metadata
   was not refreshed. Fix: re-import IdP metadata and restart auth-service.
2. `AccountLockedError` — 5 failed attempts lock the account for 30 minutes.
3. Clock skew — if the LMS server clock drifts > 90 seconds, SAML assertions
   are rejected as "not yet valid". Verify NTP sync.

### Symptom: enrollment stuck in PENDING
Enrollment jobs call the student-information-system nightly. If the SIS API
returns 503, enrollments retry next night; students see PENDING status.
