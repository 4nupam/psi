# Database Design

## 1. Design Principles

- **Engine**: PostgreSQL 16 with `pgvector` (`vector(384)`) and `pgcrypto` extensions.
- **Primary Keys**: UUID v4 (`uuid` type) on all core entities to avoid enumerable IDs.
- **Tenant Isolation**: Every tenant-owned table carries an explicit `organization_id` foreign key (`ON DELETE CASCADE`), indexed for fast tenant-scoped queries, reinforced by PostgreSQL Row-Level Security (RLS) policies on tenant tables.
- **Timestamps**: `created_at` and `updated_at` (`TIMESTAMPTZ`, UTC) on mutable entities.
- **Migrations**: Managed exclusively via Alembic (`backend/alembic/`).

---

## 2. Entity Relationship Diagram

```mermaid
erDiagram
    ORGANIZATIONS ||--o{ USERS : employs
    ORGANIZATIONS ||--o{ ASSISTANTS : owns
    ORGANIZATIONS ||--o{ DOCUMENTS : owns
    ORGANIZATIONS ||--o{ DOCUMENT_CHUNKS : owns
    ORGANIZATIONS ||--o{ DOCUMENT_PROCESSING_JOBS : queues
    ORGANIZATIONS ||--o{ USAGE_LOGS : records
    ORGANIZATIONS ||--o{ CONVERSATIONS : owns

    DOCUMENTS ||--o{ DOCUMENT_CHUNKS : splits_into
    DOCUMENTS ||--o{ DOCUMENT_PROCESSING_JOBS : processed_by
    ASSISTANTS ||--o{ USAGE_LOGS : generates
    ASSISTANTS ||--o{ CONVERSATIONS : hosts
    CONVERSATIONS ||--o{ MESSAGES : contains

    ORGANIZATIONS {
        uuid id PK
        string name
        string slug UK
        int max_documents
        timestamp created_at
        timestamp updated_at
    }

    USERS {
        uuid id PK
        uuid organization_id FK
        string email UK
        string full_name
        string password_hash
        string role
        boolean is_active
        timestamp created_at
        timestamp updated_at
    }

    ASSISTANTS {
        uuid id PK
        uuid organization_id FK
        string name
        text description
        string token_hash UK
        text token_encrypted
        string token_prefix
        boolean is_active
        jsonb settings
        timestamp token_rotated_at
        timestamp created_at
        timestamp updated_at
    }

    DOCUMENTS {
        uuid id PK
        uuid organization_id FK
        uuid uploaded_by_user_id FK
        string original_filename
        string storage_key UK
        string content_sha256
        bigint file_size_bytes
        int page_count
        string status
        text error_message
        timestamp indexed_at
        timestamp created_at
        timestamp updated_at
    }

    DOCUMENT_CHUNKS {
        uuid id PK
        uuid organization_id FK
        uuid document_id FK
        string document_name
        int page_number
        int chunk_index
        text content
        int token_count
        vector embedding
        tsvector search_tsv
        jsonb chunk_metadata
        timestamp created_at
    }

    DOCUMENT_PROCESSING_JOBS {
        uuid id PK
        uuid organization_id FK
        uuid document_id FK
        string status
        string stage
        int progress_pct
        int attempt_count
        int max_attempts
        text error_message
        timestamp locked_at
        timestamp started_at
        timestamp completed_at
        timestamp created_at
        timestamp updated_at
    }

    CONVERSATIONS {
        uuid id PK
        uuid organization_id FK
        uuid assistant_id FK
        string visitor_session_id
        timestamp created_at
        timestamp updated_at
    }

    MESSAGES {
        uuid id PK
        uuid organization_id FK
        uuid conversation_id FK
        string role
        text content
        string answer_status
        jsonb citations
        jsonb decision_summaries
        timestamp created_at
    }

    USAGE_LOGS {
        uuid id PK
        uuid organization_id FK
        uuid assistant_id FK
        string question_type
        string answer_status
        boolean needs_human_review
        int decision_count
        int prompt_tokens
        int completion_tokens
        int latency_ms
        timestamp created_at
    }
```

---

## 3. Table Specifications

### 3.1 `organizations`
- `id`: `UUID PRIMARY KEY DEFAULT gen_random_uuid()`
- `name`: `VARCHAR(160) NOT NULL`
- `slug`: `VARCHAR(180) NOT NULL UNIQUE`
- `max_documents`: `INTEGER NOT NULL DEFAULT 10` (enforces the mandatory 10-PDF limit at org config level)
- `created_at`, `updated_at`: `TIMESTAMPTZ NOT NULL DEFAULT now()`

### 3.2 `users`
- `id`: `UUID PRIMARY KEY DEFAULT gen_random_uuid()`
- `organization_id`: `UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE`
- `email`: `VARCHAR(255) NOT NULL UNIQUE`
- `full_name`: `VARCHAR(160) NOT NULL`
- `password_hash`: `VARCHAR(255) NOT NULL` (Argon2id/bcrypt hash)
- `role`: `VARCHAR(32) NOT NULL DEFAULT 'admin'`
- `is_active`: `BOOLEAN NOT NULL DEFAULT TRUE`
- `created_at`, `updated_at`: `TIMESTAMPTZ NOT NULL DEFAULT now()`
- **Indexes**: `ix_users_organization_id` on `(organization_id)`.

### 3.3 `assistants`
- `id`: `UUID PRIMARY KEY DEFAULT gen_random_uuid()`
- `organization_id`: `UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE`
- `name`: `VARCHAR(160) NOT NULL`
- `description`: `TEXT`
- `token_hash`: `VARCHAR(64) NOT NULL UNIQUE` (hex-encoded SHA-256 of raw bearer/URL token for fast O(1) lookup without storing raw tokens in plaintext)
- `token_encrypted`: `TEXT NOT NULL` (Fernet-encrypted token using `TOKEN_ENCRYPTION_KEY`, decrypted ONLY for authenticated org admin dashboard display/embed generation)
- `token_prefix`: `VARCHAR(16) NOT NULL` (e.g., `ast_x9K2...` for UI masking)
- `is_active`: `BOOLEAN NOT NULL DEFAULT TRUE`
- `settings`: `JSONB NOT NULL DEFAULT '{}'` (welcome message, theme accent, allowed embed origins)
- `token_rotated_at`: `TIMESTAMPTZ NOT NULL DEFAULT now()`
- `created_at`, `updated_at`: `TIMESTAMPTZ NOT NULL DEFAULT now()`
- **Indexes**: `ix_assistants_organization_id`, `ux_assistants_token_hash`.
- **Constraint**: For MVP clarity, one primary active assistant per org (multiple allowed by schema, enforced/surfaced cleanly in dashboard).

### 3.4 `documents`
- `id`: `UUID PRIMARY KEY DEFAULT gen_random_uuid()`
- `organization_id`: `UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE`
- `uploaded_by_user_id`: `UUID REFERENCES users(id) ON DELETE SET NULL`
- `original_filename`: `VARCHAR(255) NOT NULL`
- `storage_key`: `VARCHAR(512) NOT NULL UNIQUE` (UUID-based path: `org_<uuid>/<doc_uuid>.pdf`)
- `content_sha256`: `VARCHAR(64) NOT NULL`
- `file_size_bytes`: `BIGINT NOT NULL` (`CHECK (file_size_bytes > 0 AND file_size_bytes <= 10485760)`)
- `page_count`: `INTEGER NOT NULL` (`CHECK (page_count >= 1 AND page_count <= 20)`)
- `status`: `VARCHAR(32) NOT NULL` (`uploaded`, `queued`, `processing`, `indexed`, `failed`, `deleting`)
- `error_message`: `TEXT`
- `indexed_at`: `TIMESTAMPTZ`
- `created_at`, `updated_at`: `TIMESTAMPTZ NOT NULL DEFAULT now()`
- **Constraints**:
  - `uq_documents_org_sha256 UNIQUE (organization_id, content_sha256)` — prevents duplicate PDF uploads within the same organization while allowing two different organizations to independently upload the same public file!
- **Indexes**: `ix_documents_org_status` on `(organization_id, status)`.

### 3.5 `document_chunks`
- `id`: `UUID PRIMARY KEY DEFAULT gen_random_uuid()`
- `organization_id`: `UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE`
- `document_id`: `UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE`
- `document_name`: `VARCHAR(255) NOT NULL` (denormalized `original_filename` for fast citation assembly)
- `page_number`: `INTEGER NOT NULL CHECK (page_number >= 1)`
- `chunk_index`: `INTEGER NOT NULL CHECK (chunk_index >= 0)`
- `content`: `TEXT NOT NULL`
- `token_count`: `INTEGER NOT NULL`
- `embedding`: `VECTOR(384) NOT NULL` (`BAAI/bge-small-en-v1.5` 384-dim normalized float32)
- `search_tsv`: `TSVECTOR GENERATED ALWAYS AS (to_tsvector('english', coalesce(document_name, '') || ' ' || content)) STORED`
- `chunk_metadata`: `JSONB NOT NULL DEFAULT '{}'` (section heading if detected, char offsets)
- `created_at`: `TIMESTAMPTZ NOT NULL DEFAULT now()`
- **Indexes**:
  - `ix_chunks_org_doc` on `(organization_id, document_id, page_number, chunk_index)`
  - `ix_chunks_embedding_hnsw` USING `hnsw (embedding vector_cosine_ops)` WITH `(m = 16, ef_construction = 64)`
  - `ix_chunks_search_tsv_gin` USING `gin (search_tsv)`
- **Search Safety Rule**: Every retrieval query MUST join `documents d ON d.id = c.document_id` with `WHERE c.organization_id = :org_id AND d.organization_id = :org_id AND d.status = 'indexed'`. Partially processed or failed documents are never exposed.

### 3.6 `document_processing_jobs`
- `id`: `UUID PRIMARY KEY DEFAULT gen_random_uuid()`
- `organization_id`: `UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE`
- `document_id`: `UUID NOT NULL REFERENCES documents(id) ON DELETE CASCADE`
- `status`: `VARCHAR(32) NOT NULL DEFAULT 'queued'` (`queued`, `running`, `succeeded`, `failed`)
- `stage`: `VARCHAR(64) NOT NULL DEFAULT 'queued'` (`queued`, `extracting_text`, `chunking`, `generating_embeddings`, `indexing_vectors`, `completed`, `failed`)
- `progress_pct`: `INTEGER NOT NULL DEFAULT 0 CHECK (progress_pct >= 0 AND progress_pct <= 100)`
- `attempt_count`: `INTEGER NOT NULL DEFAULT 0`
- `max_attempts`: `INTEGER NOT NULL DEFAULT 3`
- `error_message`: `TEXT`
- `locked_at`: `TIMESTAMPTZ` (used with `FOR UPDATE SKIP LOCKED` for safe worker claiming)
- `started_at`, `completed_at`: `TIMESTAMPTZ`
- `created_at`, `updated_at`: `TIMESTAMPTZ NOT NULL DEFAULT now()`
- **Indexes**: `ix_jobs_status_created` on `(status, created_at)`, `ix_jobs_org_doc` on `(organization_id, document_id)`.

### 3.7 `conversations` & `messages` (Optional Visitor Session Persistence)
- `conversations`: groups a visitor's chat session (`visitor_session_id` UUID generated client-side, scoped strictly to `organization_id` + `assistant_id`).
- `messages`: stores visitor question and structured assistant response (`answer_status`, `citations` JSONB, `decision_summaries` JSONB) so multi-turn UI refresh works without cross-tenant leakage.

### 3.8 `usage_logs`
- `id`: `UUID PRIMARY KEY DEFAULT gen_random_uuid()`
- `organization_id`: `UUID NOT NULL REFERENCES organizations(id) ON DELETE CASCADE`
- `assistant_id`: `UUID REFERENCES assistants(id) ON DELETE SET NULL`
- `question_type`: `VARCHAR(64) NOT NULL`
- `answer_status`: `VARCHAR(48) NOT NULL` (`answered`, `insufficient_information`, `needs_human_review`, `error`)
- `needs_human_review`: `BOOLEAN NOT NULL DEFAULT FALSE`
- `decision_count`: `INTEGER NOT NULL DEFAULT 0`
- `prompt_tokens`: `INTEGER NOT NULL DEFAULT 0`
- `completion_tokens`: `INTEGER NOT NULL DEFAULT 0`
- `latency_ms`: `INTEGER NOT NULL DEFAULT 0`
- `created_at`: `TIMESTAMPTZ NOT NULL DEFAULT now()`
- **Indexes**: `ix_usage_logs_org_created` on `(organization_id, created_at DESC)`.

---

## 4. Row-Level Security (Defense-in-Depth)

While the Repository layer explicitly enforces `WHERE organization_id = :current_org_id` on every query, PostgreSQL RLS is also enabled on tenant-owned tables (`documents`, `document_chunks`, `document_processing_jobs`, `assistants`, `conversations`, `messages`, `usage_logs`) via a transaction-local session variable `app.current_organization_id`:

```sql
ALTER TABLE document_chunks ENABLE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation_chunks ON document_chunks
    USING (
        current_setting('app.current_organization_id', true) IS NULL
        OR organization_id = current_setting('app.current_organization_id', true)::uuid
    );
```

When a request or worker operates inside a tenant-scoped session, our repository helper executes `SELECT set_config('app.current_organization_id', :org_id, true)` (transaction-local `SET LOCAL` equivalent) before running tenant queries. Note that `organizations`, `users`, and public assistant token-hash lookup run in explicit unscoped auth context prior to tenant resolution, and immediately bind `app.current_organization_id` once the user or assistant token is verified.
