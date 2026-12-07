# API Reference

Base URL (local dev): `http://localhost:8000`  
API Prefix: `/api/v1`

All error responses use a consistent JSON envelope:
```json
{
  "error": {
    "code": "DOCUMENT_LIMIT_EXCEEDED",
    "message": "Organization has reached the maximum limit of 10 PDF documents.",
    "details": { "limit": 10, "current": 10 },
    "request_id": "req_9f2c1a..."
  }
}
```

---

## 1. Health & Readiness

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | Public | Liveness probe (`{"status": "ok"}`) |
| `GET` | `/ready` | Public | Readiness probe verifying PostgreSQL + `pgvector` connectivity |

---

## 2. Authentication & Organization Account

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register` | Public | Register new organization + admin user; sets JWT cookie & returns access token |
| `POST` | `/api/v1/auth/login` | Public | Authenticate admin user; returns JWT & user/org profile |
| `POST` | `/api/v1/auth/logout` | Admin JWT | Clear auth cookie |
| `GET` | `/api/v1/auth/me` | Admin JWT | Return current authenticated user & organization |

### `POST /api/v1/auth/register`
Request:
```json
{
  "organization_name": "Apex University",
  "full_name": "Jane Doe",
  "email": "admin@apex.edu",
  "password": "StrongPassword123!"
}
```
Response (`201 Created`):
```json
{
  "access_token": "<jwt>",
  "token_type": "bearer",
  "user": { "id": "...", "email": "admin@apex.edu", "full_name": "Jane Doe", "role": "admin" },
  "organization": { "id": "...", "name": "Apex University", "slug": "apex-university", "max_documents": 10 }
}
```

---

## 3. Dashboard

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/dashboard` | Admin JWT | Summary stats: document count/limit, indexed count, active assistant info, usage totals |

---

## 4. Documents & Knowledge Base

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/documents/upload` | Admin JWT | Upload PDF (`multipart/form-data`, field `file`). Validates `<=10` docs, `<=20` pages, `<=10` MB, `%PDF-` signature, duplicates. Returns `202 Accepted` with `document` and `job`. |
| `GET` | `/api/v1/documents` | Admin JWT | Paginated list of organization documents (`?page=1&page_size=20`) |
| `GET` | `/api/v1/documents/{document_id}` | Admin JWT | Get document metadata + latest job status (org-scoped) |
| `DELETE` | `/api/v1/documents/{document_id}` | Admin JWT | Delete document, chunks, jobs, and private PDF file (org-scoped) |

### Mandatory Upload Error Codes
- `400 INVALID_PDF_FILE`: Not a valid PDF or unreadable/encrypted PDF or empty text.
- `409 DUPLICATE_DOCUMENT`: Same SHA-256 PDF already uploaded to this organization.
- `413 FILE_SIZE_EXCEEDED`: File exceeds 10 MB (`10,485,760` bytes).
- `422 PAGE_LIMIT_EXCEEDED`: PDF exceeds 20 pages.
- `422 DOCUMENT_LIMIT_EXCEEDED`: Organization already has 10 documents.

---

## 5. Processing Jobs

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/jobs/{job_id}` | Admin JWT | Poll processing status (`status`, `stage`, `progress_pct`, `error_message`) |

---

## 6. Assistant & Embed Management

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/assistants` | Admin JWT | Create an organization assistant and generate secure random token |
| `GET` | `/api/v1/assistants` | Admin JWT | List organization assistants |
| `GET` | `/api/v1/assistants/{assistant_id}` | Admin JWT | Get assistant configuration & masked token prefix |
| `POST` | `/api/v1/assistants/{assistant_id}/regenerate-token` | Admin JWT | Rotate token (immediately invalidates prior token) |
| `GET` | `/api/v1/assistants/{assistant_id}/embed` | Admin JWT | Return full assistant URL, `<iframe>` embed snippet, and JS widget snippet |

---

## 7. Public Visitor Assistant (No Login Required)

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/public/assistants/{token}` | Assistant Token | Validate token and return public assistant metadata (name, welcome message, theme) |
| `GET` | `/api/v1/public/assistants/{token}/history` | Assistant Token | Return persisted chronological conversation history for `?visitor_session_id=...` |
| `POST` | `/api/v1/public/assistants/{token}/ask` | Assistant Token | Ask natural-language question; runs Retrieval -> LLM -> System 1 -> Aggregation -> Grounded Answer |

*(Note: For convenience and direct alignment with assignment conceptual endpoint `POST /api/ask`, `POST /api/v1/public/assistants/{token}/ask` is the primary REST path, and we also expose `POST /api/ask` accepting `{"token": "...", "question": "..."}` delegating to the exact same service.)*

### `POST /api/v1/public/assistants/{token}/ask`
Request:
```json
{
  "question": "I'm in second year, my GPA is 8.5, and I already have a sports scholarship. Am I eligible?",
  "visitor_session_id": "optional-uuid"
}
```
Response (`200 OK`):
```json
{
  "answer": "You are not eligible for the Merit Scholarship...",
  "answer_status": "answered",
  "needs_human_review": false,
  "citations": [
    {
      "document_id": "...",
      "document_name": "Scholarship_Rules.pdf",
      "page_number": 4,
      "snippet": "Applicants must be in 2nd or 3rd year with a minimum GPA of 8.0..."
    }
  ],
  "decision_summary": {
    "question_type": "multi_condition_decision",
    "overall_outcome": "ineligible",
    "combination_rule": "all_of_with_disqualifier",
    "decisions": [
      {
        "decision_id": "year_eligibility",
        "decision_name": "Academic Year Eligibility",
        "decision_type": "choice",
        "input_summary": { "year": "2nd year" },
        "result": "eligible_year",
        "status": "decided",
        "confidence": 0.94,
        "abstain": false,
        "evidence_references": [{ "document_name": "Scholarship_Rules.pdf", "page_number": 4 }],
        "explanation": "Second-year students meet the 2nd/3rd year requirement."
      }
    ]
  },
  "missing_information": [],
  "latency_ms": 642
}
```

---

## 8. Usage Analytics

| Method | Path | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/usage` | Admin JWT | Return aggregate counts (`total_asked`, `answered`, `insufficient_information`, `needs_human_review`, `error`), avg latency, and recent query stats |
