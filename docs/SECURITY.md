# Security Architecture

## 1. Threat Model & Security Objectives

The platform handles confidential internal organization PDFs and exposes unauthenticated public visitor chat endpoints via assistant tokens. Key security guarantees:

1. **Zero Cross-Tenant Data Leakage**: Organization A must never read, retrieve, infer, or modify Organization B's documents, chunks, embeddings, assistants, or usage metrics.
2. **Privilege Separation**: Public assistant tokens grant read-only Q&A execution on a single assistant's indexed knowledge base; they can never access administrative APIs, raw PDFs, or dashboard routes.
3. **Zero Secret Exposure**: Assistant URLs/tokens contain no credentials, passwords, or document metadata; API responses never leak stack traces, internal SQL errors, or LLM private chain-of-thought.

---

## 2. Multi-Tenant Isolation Controls

1. **Repository-Level Tenant Scoping**:
   - Every repository method serving tenant data requires `organization_id: UUID` as a mandatory parameter (not optional).
   - There are no "get document by ID" or "search chunks" methods without `organization_id` in the `WHERE` clause.
2. **PostgreSQL Row-Level Security (RLS)**:
   - Tenant tables (`documents`, `document_chunks`, `document_processing_jobs`, `assistants`, `conversations`, `messages`, `usage_logs`) bind `app.current_organization_id` transaction-locally (`set_config(..., true)`) as defense-in-depth.
3. **Private Object/File Storage Isolation**:
   - Uploaded PDFs are stored on private disk storage outside any static/public web directory under `STORAGE_DIR/org_<organization_id>/<document_id>.pdf`.
   - No direct URL serves raw PDF files to the public internet.
4. **Cross-Tenant Verification**:
   - Dedicated integration suite (`tests/integration/test_tenant_isolation.py`) tests cross-tenant document reads, deletions, job lookups, vector retrieval, assistant token manipulation, and token-to-admin escalation attempts.

---

## 3. Authentication & Token Architecture

### 3.1 Administrative JWT Authentication
- **Password Hashing**: Argon2id via `pwdlib[argon2]` (falling back safely with explicit strong parameters; never plaintext or MD5/SHA).
- **JWT Signing**: HS256 (or RS256) signed with `JWT_SECRET_KEY` (minimum 32-byte entropy), containing `sub` (`user_id`), `org_id` (`organization_id`), `token_type: "admin_access"`, `iat`, `exp` (short-lived access token, e.g., 60 min; delivered via HTTP-only `SameSite=Lax` cookie + Bearer header support for API clients).
- **Token Type Enforcement**: `get_current_admin` dependency explicitly verifies `token_type == "admin_access"` and fetches the active user & organization from DB.

### 3.2 Public Assistant Token Architecture
- **Generation**: `ast_` + `secrets.token_urlsafe(32)` (256 bits of CSPRNG entropy).
- **Storage**:
  - `token_hash = sha256(raw_token)` stored with a `UNIQUE` index for constant-shape server-side validation.
  - `token_encrypted = Fernet(TOKEN_ENCRYPTION_KEY).encrypt(raw_token)` stored so authenticated organization admins can retrieve their active URL and iframe embed code from the dashboard without exposing plaintext tokens in database backups.
- **Validation**:
  - Public endpoints hash the incoming token and look up `assistants WHERE token_hash = :hash AND is_active = true`.
  - No secrets, passwords, org names (other than public assistant title), or document contents are encoded inside the token.
- **Revocation / Rotation**:
  - `POST /api/v1/assistants/{id}/regenerate-token` atomically replaces `token_hash`, `token_encrypted`, and `token_rotated_at` in one DB transaction. The previous token stops working immediately.

---

## 4. PDF Upload & File Security

1. **Size Validation**: Enforced both during streaming upload read (aborting early if > 10 MB = 10,485,760 bytes) and in DB constraints.
2. **MIME & Magic-Byte Validation**: Require `application/pdf` (or `.pdf` upload) AND inspect the first bytes for `%PDF-` signature (`b"%PDF-"`).
3. **Structural PDF Validation**: Open with PyMuPDF (`fitz.open(stream=..., filetype="pdf")`) inside a guarded handler; verify non-encrypted/readable, `1 <= page_count <= 20`, and reject malformed/corrupted files.
4. **Path Traversal Prevention**: Original filename is sanitized for display only (`os.path.basename` + control-char stripping); actual disk path uses server-generated UUIDs (`<org_uuid>/<doc_uuid>.pdf`).
5. **Quota & Duplicate Enforcement**: Transactional check against `COUNT(documents WHERE organization_id = :org_id AND status != 'deleting') < 10` and `content_sha256` uniqueness per organization.

---

## 5. Public Endpoint Hardening & Rate Limiting

- **Rate Limiting**: In-memory / Redis-ready sliding-window rate limiter on `POST /api/v1/public/assistants/{token}/ask` (e.g., 30 requests/minute per IP + 60 requests/minute per assistant token) and `GET /api/v1/public/assistants/{token}` (60 requests/minute per IP), returning HTTP `429 Too Many Requests` with `Retry-After`.
- **Input Validation**: Pydantic v2 enforces `question` stripped length (`1 <= len <= 2000` chars), rejecting empty/whitespace-only questions with HTTP `422` / `400`.
- **CORS & Iframe Headers**:
  - Administrative API endpoints restrict CORS to `FRONTEND_ORIGIN` (`http://localhost:3000` in dev) with credentials enabled.
  - Public assistant API endpoints allow controlled cross-origin requests for embedded widgets (`POST /api/v1/public/assistants/{token}/ask`).
  - Frontend `/embed/[token]` route sets `Content-Security-Policy: frame-ancestors *` (or configurable allowed origins per assistant) while dashboard `/dashboard/*` routes set `X-Frame-Options: DENY` / `frame-ancestors 'self'` to prevent clickjacking of admin actions.

---

## 6. AI & Prompt Injection Guardrails

- **System / Data Separation**: Retrieved PDF chunks and visitor questions are clearly delimited as untrusted/data blocks in Gemini prompts, with system instructions prohibiting overriding grounding rules or disclosing prompt instructions.
- **No Chain-of-Thought Disclosure**: Gemini structured schemas request only factual extractions, query plans, and user-facing grounded explanations. Internal reasoning traces are never returned to clients.
- **Citation Verification**: Every document/page reference in the final response is validated against the tenant's retrieved chunk set before serialization.
- **Safe Error Responses**: Internal provider keys (`GEMINI_API_KEY`), SQL errors, and stack traces are logged server-side with `request_id` and mapped to clean, user-safe JSON error envelopes (`code`, `message`, `request_id`).
