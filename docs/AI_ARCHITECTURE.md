# AI & System 1 Decision Architecture

## 1. Core Architectural Philosophy

The primary requirement of this system is that **not every question is a text-generation problem**. Relying on a single LLM prompt (`Question -> LLM -> answer + decisions`) fails to separate semantic understanding from calibrated structured decision-making and deterministic business logic.

We implement a **4-Role Collaborative Pipeline**:

| Component | Technology | Explicit Responsibilities | What It Must NEVER Do |
| :--- | :--- | :--- | :--- |
| **A. Retrieval System** | PyMuPDF + `BAAI/bge-small-en-v1.5` + PostgreSQL (`pgvector` HNSW + FTS `tsvector` + RRF) | Extract page-aware text, embed chunks, enforce SQL tenant isolation, retrieve & rerank relevant policy/fact chunks with exact `document_name` and `page_number`. | Never invent facts, filter tenants only in Python memory, or cross tenant boundaries. |
| **B. LLM (System 2)** | Google Gemini API (`google-genai`, structured Pydantic outputs) | 1) Understand natural-language questions & extract visitor-supplied facts.<br/>2) Classify intent & determine if structured decisions are needed.<br/>3) Decompose multi-condition questions & extract rule criteria from retrieved chunks.<br/>4) Synthesize final natural-language answer from evidence + decision results. | Never act as the sole decision evaluator for structured eligibility/routing checks, never hardcode org rules, never fabricate citations, never expose private CoT. |
| **C. System 1 Decision Models** | **Laya (`laya` 0.5.12 — `convaiinnovations/laya-typed-decisions`)** behind `System1DecisionProvider` (with optional `TypeSafeJevProvider` adapter) | Evaluate individual structured sub-decisions in a single non-autoregressive pass:<br/>• **Choice** (which policy category/tier applies?)<br/>• **Noul / Boolean** (is condition/exclusion met?)<br/>• **Score** (how strongly does evidence support an outcome?)<br/>Returns calibrated probabilities, conformal `prediction_set`, and `abstain` flag. | Never generate free-form prose, never evaluate raw arithmetic formulas where exact numeric comparison is required. |
| **D. Deterministic Application Logic** | Python domain orchestrator, `PolicyPredicateEvaluator`, `DecisionAggregator`, `CitationValidator` | 1) Evaluate exact numeric/set predicates extracted from policy text (e.g., `gpa >= min_gpa`).<br/>2) Execute independent decisions concurrently (`asyncio.gather`).<br/>3) Aggregate decisions (`ALL_OF`, `ANY_OF`, disqualifier overrides, `indeterminate`/`abstain` handling).<br/>4) Validate citations against retrieved chunks & trigger insufficient-info fallback. | Never masquerade simple `if/else` statements as a System 1 model; never hardcode tenant-specific policy thresholds. |

---

## 2. PDF Extraction & Page-Aware Chunking

1. **Extraction (`backend/app/modules/ingestion/extractor.py`)**:
   - Uses PyMuPDF (`fitz`) to iterate pages `1..N` (`N <= 20`).
   - Normalizes whitespace while preserving paragraph boundaries and table-like line breaks.
   - Records per-page character counts; if total extracted text across all pages is empty (e.g. scanned image PDF), marks job failed with a clear user-facing message explaining OCR is not supported.
2. **Page-Aware Chunking (`backend/app/modules/ingestion/chunker.py`)**:
   - Splits **within page boundaries** first (never merges text across two pages into one chunk without splitting), guaranteeing every chunk maps deterministically to a single exact `page_number`.
   - Target chunk size: **~400 tokens (~1,600 chars)** with **~60-token (~240-char) overlap** on paragraph/sentence boundaries.
   - Each chunk carries: `organization_id`, `document_id`, `document_name`, `page_number`, `chunk_index`, `content`, `token_count`, `chunk_metadata`.

---

## 3. Embedding & Vector Indexing

- **Model**: `BAAI/bge-small-en-v1.5` via `sentence-transformers` (384 dimensions, normalized L2 embeddings, fast local inference on CPU/Apple Silicon MPS, zero external API cost for indexing).
- **Storage**: PostgreSQL `pgvector` column `VECTOR(384)` with HNSW cosine index (`vector_cosine_ops`).
- **Batching**: Chunks are encoded in batches of 32 during worker ingestion and committed atomically alongside `documents.status = 'indexed'`.

---

## 4. Tenant-Scoped Hybrid Retrieval & Reranking

1. **Query Embedding**: Visitor question (plus LLM-normalized search query) is embedded using the same `BAAI/bge-small-en-v1.5` model.
2. **Dual SQL Retrieval (Strictly Tenant-Filtered)**:
   - **Dense Vector Search**: Top 12 chunks ordered by cosine distance (`1 - (embedding <=> :q_vec)`), joined with `documents` where `organization_id = :org_id AND d.status = 'indexed'`.
   - **Sparse Full-Text Search**: Top 12 chunks matching `websearch_to_tsquery('english', :query)` against `search_tsv` GIN index (`ts_rank_cd`), catching exact policy numbers, acronyms, form names, and proper nouns.
3. **Reciprocal Rank Fusion (RRF)**:
   $$\text{RRF}(d) = \frac{w_{\text{vec}}}{k + r_{\text{vec}}(d)} + \frac{w_{\text{fts}}}{k + r_{\text{fts}}(d)} \quad (k = 60)$$
4. **Reranking & Deduplication**:
   - Near-duplicate overlapping chunks from the same document/page are deduplicated using Jaccard token overlap threshold (`> 0.80`).
   - Top **6** chunks within a strict context budget (~3,000 tokens) are selected, preserving exact `document_name`, `page_number`, and hybrid score.
5. **Insufficient Relevance Gate**:
   - If zero chunks match OR top normalized semantic similarity (`cosine_sim`) is below the configurable floor (e.g., `< 0.32` with no strong FTS match), the pipeline short-circuits cleanly to `insufficient_information` without hallucinating.

---

## 5. System 1 Technology Selection & Verification

### 5.1 Selected Technology: **Laya (`laya` 0.5.12)**
We investigated both **Laya** (`convaiinnovations/laya`) and **TypeSafe Jev** (`typesafe-sdk` / `api.typesafe.ai/v1/systemone`):

| Criterion | Laya (`convaiinnovations/laya-typed-decisions` / `laya`) | TypeSafe Jev (`typesafe-sdk`) |
| :--- | :--- | :--- |
| **License & Hosting** | Open-source Apache 2.0; runs 100% locally in Python (`>=3.10`) | Proprietary cloud API requiring paid `TYPESAFE_API_KEY` |
| **Architecture** | Non-autoregressive ModernBERT-large System 1 encoder (421M params, ~807 MB, ~40 ms/pass) | Hosted System 1 model (`/v1/systemone`) |
| **Supported Primitives** | `choice`, `score`, `noul` (boolean yes/no) | `choice`, `score`, `noul` |
| **Calibration & Uncertainty** | Calibrated `probabilities`, conformal `prediction_set`, `abstain`, `unbound`, `route` | Calibrated probabilities |
| **Multi-Tenant Privacy** | Zero third-party data transfer for System 1 inference | Sends state payload to external API |

**Decision**: Use **Laya** (`convaiinnovations/laya-typed-decisions` via `laya.Agent("convaiinnovations/laya-typed-decisions")`, falling back to `convaiinnovations/laya` if needed) as our primary System 1 provider, abstracted behind `System1DecisionProvider` so `TypeSafeJevProvider` can also be enabled via configuration (`SYSTEM1_PROVIDER=typesafe_jev` + `TYPESAFE_API_KEY`).

### 5.2 Why Laya + Deterministic Predicate Evaluator?
System 1 models like Laya excel at **semantic classification, policy-category selection (`Choice`), boolean condition/exclusion assessment (`Noul`), and support scoring (`Score`)** over unstructured policy text + user state. However, for strict arithmetic comparisons (e.g., `GPA 8.5 >= 8.0` or `Year 2 in {2, 3}`), neural classifiers can mis-handle edge numeric boundaries (`7.99` vs `8.00`).
Therefore:
- **Semantic / categorical / exclusionary conditions** are evaluated by **Laya System 1** (`choice`, `noul`, `score`).
- **Explicit numeric/set predicates** extracted by the LLM from retrieved policy chunks are evaluated by a **Deterministic Policy Predicate Evaluator** (`NumericComparison` / `SetMembership`) and paired with Laya's `Score` / `Noul` policy-support assessment—without ever hardcoding organization-specific rules in code!
- If either policy threshold evidence OR required user input is missing, the decision returns `indeterminate` (never guessing).

---

## 6. LLM Orchestration & Decomposition Flow

### Stage 1: Question Understanding (`QueryAnalysis` Pydantic schema)
Gemini receives ONLY the visitor question (plus optional recent turn summary) and outputs:
- `question_type`: `direct_info | policy | procedural | multi_condition_decision | comparison | out_of_scope`
- `requires_structured_decisions`: `bool`
- `extracted_user_facts`: key-value facts explicitly stated by the visitor (e.g., `{"year": 2, "gpa": 8.5, "existing_scholarship": "sports scholarship"}`)
- `search_queries`: 1–3 concise retrieval queries

### Stage 2: Evidence-Driven Decomposition (`DecisionPlan` Pydantic schema)
Triggered when `requires_structured_decisions == True` and relevant chunks were retrieved.
Gemini inspects **retrieved tenant chunks + `extracted_user_facts`** and outputs a `DecisionPlan`:
- `combination_mode`: `all_of | any_of | categorize_and_check`
- `missing_user_inputs`: list of facts required by the retrieved policy that the visitor did NOT provide
- `tasks`: list of independent `DecisionTask` items, each specifying:
  - `decision_id`, `decision_name`
  - `decision_type`: `choice | boolean | score` (plus optional `numeric_predicate` derived strictly from a cited retrieved chunk)
  - `instructions`: clear prompt for System 1
  - `criteria`: choice options / score rubric / true-false definitions derived from policy text
  - `evidence_chunk_ids`: which retrieved chunks establish this rule
  - `required_facts`: facts needed to evaluate

### Stage 3: Concurrent System 1 Execution (`DecisionRunner`)
- Independent `DecisionTask` items run concurrently using `asyncio.gather` over a bounded `ThreadPoolExecutor` (protecting Laya model thread safety via a semaphore/lock or batched single-pass `agent.predict(state, questions)` call!).
- Note: Laya natively supports evaluating **multiple typed questions in a single forward pass** (`agent.predict(state, questions={q1: ..., q2: ...})`) AND independent calls across distinct evidence contexts can run concurrently! We will use both: parallel execution across distinct decision contexts and Laya's native multi-question single-pass evaluation.
- Each produces a standardized `DecisionResult`:
  ```python
  class DecisionResult(BaseModel):
      decision_id: str
      decision_name: str
      decision_type: Literal["choice", "boolean", "score", "predicate"]
      input_summary: dict[str, Any]
      result: str | bool | int | float | None  # None when indeterminate
      status: Literal["decided", "indeterminate", "error"]
      confidence: float | None
      abstain: bool = False
      prediction_set: list[str] = []
      evidence_references: list[CitationRef]
      explanation: str
  ```

### Stage 4: Deterministic Decision Aggregation (`DecisionAggregator`)
Application logic combines `DecisionResult`s without calling an LLM:
- If `missing_user_inputs` is non-empty or any mandatory condition is `indeterminate` / `abstain=True`:
  - Overall outcome = `indeterminate`, `needs_human_review = True` (or requests missing info clearly).
- For `all_of` eligibility with disqualifiers:
  - If any disqualifier boolean evaluates `True` (e.g., `has_disqualifying_sports_scholarship == True`), overall outcome = `ineligible` even if GPA/year passed.
  - Else if all prerequisites pass -> `eligible`.
  - Else -> `ineligible`.
- For `choice` + `score`:
  - Preserves selected policy category + policy support score + conformal ambiguity check (`len(prediction_set) > 1` -> `needs_human_review = True`).

---

## 7. Grounded Answer Generation & Citation Validation

1. **Answer Generation (`GroundedAnswerDraft` schema)**:
   - Gemini receives: visitor question, retrieved chunks (labeled `[CHUNK_1: filename, Page X]`), structured `DecisionResult`s, and `AggregatedOutcome`.
   - Prompt strictly enforces:
     - Rely ONLY on provided chunks and decision results.
     - Cite sources using exact `document_name` and `page_number`.
     - Never fabricate numbers, rules, or citations.
     - Do not output private chain-of-thought.
2. **Deterministic Citation Validator (`CitationValidator`)**:
   - Checks every returned citation `(document_name, page_number)` against the exact `(document_name, page_number)` pairs present in the tenant's retrieved chunk set.
   - Drops any unverified citation; if all citations were invalid on a factual claim, downgrades `answer_status` to `needs_human_review`.
3. **Final Response Envelope**:
   - `answer`: user-facing natural-language answer
   - `answer_status`: `answered | insufficient_information | needs_human_review | error`
   - `citations`: deduplicated list of `{ document_id, document_name, page_number, snippet }`
   - `decision_summary`: `{ question_type, overall_outcome, decisions: list[DecisionResult] }` (or `null` for non-decision factual queries)
   - `needs_human_review`: `bool`
   - `missing_information`: `list[str]`
