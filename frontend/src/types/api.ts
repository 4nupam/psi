export interface ApiErrorPayload {
  error: {
    code: string;
    message: string;
    details?: unknown;
    request_id?: string | null;
  };
}

export interface HealthResponse {
  status: string;
}

export interface ReadyResponse {
  status: string;
  database: string;
  pgvector: string;
}

export interface UserSummary {
  id: string;
  email: string;
  full_name: string;
  role: string;
}

export interface OrganizationSummary {
  id: string;
  name: string;
  slug: string;
  max_documents: number;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: UserSummary;
  organization: OrganizationSummary;
}

export interface MeResponse {
  user: UserSummary;
  organization: OrganizationSummary;
}

export interface DocumentJobSummary {
  id: string;
  status: "queued" | "running" | "succeeded" | "failed" | string;
  stage: string;
  progress_pct: number;
  error_message: string | null;
}

export interface DocumentResponse {
  id: string;
  organization_id: string;
  original_filename: string;
  file_size_bytes: number;
  page_count: number;
  status: "uploaded" | "queued" | "processing" | "indexed" | "failed" | "deleting" | string;
  error_message: string | null;
  indexed_at: string | null;
  created_at: string;
  updated_at: string;
  latest_job: DocumentJobSummary | null;
}

export interface DocumentUploadResponse {
  document: DocumentResponse;
  job: JobResponse;
}

export interface DocumentListResponse {
  items: DocumentResponse[];
  total: number;
  page: number;
  page_size: number;
  max_documents: number;
}

export interface JobResponse {
  id: string;
  organization_id: string;
  document_id: string;
  status: "queued" | "running" | "succeeded" | "failed" | string;
  stage: string;
  progress_pct: number;
  attempt_count: number;
  max_attempts: number;
  error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface AssistantResponse {
  id: string;
  organization_id: string;
  name: string;
  description: string | null;
  token_prefix: string;
  is_active: boolean;
  settings: Record<string, unknown>;
  assistant_url: string;
  embed_url: string;
  token_rotated_at: string;
  created_at: string;
  updated_at: string;
}

export interface AssistantListResponse {
  items: AssistantResponse[];
}

export interface EmbedCodeResponse {
  assistant_id: string;
  assistant_name: string;
  token_prefix: string;
  assistant_url: string;
  embed_url: string;
  iframe_code: string;
  javascript_code: string;
}

export interface PublicAssistantMetadataResponse {
  assistant_id: string;
  assistant_name: string;
  organization_name: string;
  description: string | null;
  welcome_message: string;
  is_active: boolean;
}

export interface CitationRef {
  document_id: string | null;
  document_name: string;
  page_number: number;
  snippet: string;
}

export interface DecisionResultItem {
  decision_id: string;
  decision_name: string;
  decision_type: "choice" | "boolean" | "score" | "predicate" | string;
  input_summary: Record<string, unknown>;
  result: string | boolean | number | null;
  status: "decided" | "indeterminate" | "error" | string;
  confidence: number | null;
  abstain: boolean;
  prediction_set: string[];
  is_disqualifier: boolean;
  evidence_references: CitationRef[];
  explanation: string;
}

export interface AggregatedDecisionOutcome {
  question_type: string;
  overall_outcome: string;
  combination_rule: string;
  needs_human_review: boolean;
  missing_information: string[];
  decisions: DecisionResultItem[];
  summary_text: string;
}

export interface PublicAskResponse {
  answer: string;
  answer_status: "answered" | "insufficient_information" | "needs_human_review" | "error";
  needs_human_review: boolean;
  citations: CitationRef[];
  decision_summary: AggregatedDecisionOutcome | null;
  missing_information: string[];
  conversation_id: string | null;
  latency_ms: number;
}

export interface PublicMessageItem {
  id: string;
  role: "user" | "assistant";
  content: string;
  answer_status: "answered" | "insufficient_information" | "needs_human_review" | "error" | null;
  needs_human_review: boolean;
  citations: CitationRef[];
  decision_summary: AggregatedDecisionOutcome | null;
  created_at: string;
}

export interface PublicChatHistoryResponse {
  visitor_session_id: string;
  conversation_id: string | null;
  messages: PublicMessageItem[];
}

export interface UsageLogEntry {
  id: string;
  assistant_id: string | null;
  assistant_name: string | null;
  question_type: string;
  answer_status: string;
  needs_human_review: boolean;
  decision_count: number;
  latency_ms: number;
  created_at: string;
}

export interface UsageSummaryResponse {
  total_asked: number;
  answered: number;
  insufficient_information: number;
  needs_human_review: number;
  error: number;
  avg_latency_ms: number;
  recent_logs: UsageLogEntry[];
}

export interface DashboardResponse {
  organization_id: string;
  organization_name: string;
  organization_slug: string;
  documents_total: number;
  documents_indexed: number;
  documents_processing: number;
  documents_failed: number;
  max_documents: number;
  assistants_count: number;
  usage: UsageSummaryResponse;
}
