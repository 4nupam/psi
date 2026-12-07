import { API_BASE_URL } from "@/lib/env";
import type {
  ApiErrorPayload,
  AssistantListResponse,
  AssistantResponse,
  AuthResponse,
  DashboardResponse,
  DocumentListResponse,
  DocumentResponse,
  DocumentUploadResponse,
  EmbedCodeResponse,
  JobResponse,
  MeResponse,
  PublicAskResponse,
  PublicAssistantMetadataResponse,
  PublicChatHistoryResponse,
  UsageSummaryResponse,
} from "@/types/api";

const TOKEN_STORAGE_KEY = "psi_admin_token";

export class ApiClientError extends Error {
  public readonly status: number;
  public readonly code: string;
  public readonly details?: unknown;

  constructor(message: string, status: number, code: string, details?: unknown) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) {
    window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    window.localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

async function requestJson<T>(
  path: string,
  options: RequestInit & { skipAuth?: boolean } = {}
): Promise<T> {
  const { skipAuth = false, headers, ...rest } = options;
  const mergedHeaders = new Headers(headers);

  if (!mergedHeaders.has("Content-Type") && !(rest.body instanceof FormData)) {
    mergedHeaders.set("Content-Type", "application/json");
  }

  if (!skipAuth) {
    const token = getStoredToken();
    if (token && !mergedHeaders.has("Authorization")) {
      mergedHeaders.set("Authorization", `Bearer ${token}`);
    }
  }

  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...rest,
    headers: mergedHeaders,
    credentials: skipAuth ? "omit" : "include",
  });

  if (!res.ok) {
    let parsed: ApiErrorPayload | null = null;
    try {
      parsed = (await res.json()) as ApiErrorPayload;
    } catch {
      parsed = null;
    }
    const err = parsed?.error;
    throw new ApiClientError(
      err?.message ?? `Request failed with status ${res.status}`,
      res.status,
      err?.code ?? "HTTP_ERROR",
      err?.details
    );
  }

  return (await res.json()) as T;
}

export function uploadPdfWithProgress(
  file: File,
  onProgress: (percent: number) => void
): Promise<DocumentUploadResponse> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE_URL}/api/v1/documents/upload`, true);
    xhr.withCredentials = true;

    const token = getStoredToken();
    if (token) {
      xhr.setRequestHeader("Authorization", `Bearer ${token}`);
    }

    xhr.upload.onprogress = (evt) => {
      if (evt.lengthComputable && evt.total > 0) {
        onProgress(Math.min(100, Math.round((evt.loaded / evt.total) * 100)));
      }
    };

    xhr.onload = () => {
      try {
        const json = JSON.parse(xhr.responseText || "{}") as unknown;
        if (xhr.status >= 200 && xhr.status < 300) {
          onProgress(100);
          resolve(json as DocumentUploadResponse);
        } else {
          const errPayload = json as ApiErrorPayload;
          reject(
            new ApiClientError(
              errPayload?.error?.message ?? "Upload failed.",
              xhr.status,
              errPayload?.error?.code ?? "UPLOAD_FAILED",
              errPayload?.error?.details
            )
          );
        }
      } catch {
        reject(
          new ApiClientError("Unexpected server response during upload.", xhr.status, "UPLOAD_FAILED")
        );
      }
    };

    xhr.onerror = () => {
      reject(new ApiClientError("Network error while uploading PDF.", 0, "NETWORK_ERROR"));
    };

    const formData = new FormData();
    formData.append("file", file);
    xhr.send(formData);
  });
}

export const apiClient = {
  register: (payload: {
    organization_name: string;
    full_name: string;
    email: string;
    password: string;
  }) =>
    requestJson<AuthResponse>("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  login: (payload: { email: string; password: string }) =>
    requestJson<AuthResponse>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  logout: () =>
    requestJson<{ message: string }>("/api/v1/auth/logout", {
      method: "POST",
    }),

  me: () => requestJson<MeResponse>("/api/v1/auth/me"),

  dashboard: () => requestJson<DashboardResponse>("/api/v1/dashboard"),

  usage: (limit = 20) => requestJson<UsageSummaryResponse>(`/api/v1/usage?limit=${limit}`),

  listDocuments: (page = 1, pageSize = 20) =>
    requestJson<DocumentListResponse>(`/api/v1/documents?page=${page}&page_size=${pageSize}`),

  getDocument: (documentId: string) =>
    requestJson<DocumentResponse>(`/api/v1/documents/${documentId}`),

  deleteDocument: (documentId: string) =>
    requestJson<{ message: string }>(`/api/v1/documents/${documentId}`, {
      method: "DELETE",
    }),

  getJob: (jobId: string) => requestJson<JobResponse>(`/api/v1/jobs/${jobId}`),

  listAssistants: () => requestJson<AssistantListResponse>("/api/v1/assistants"),

  createAssistant: (payload: {
    name: string;
    description?: string;
    welcome_message?: string;
  }) =>
    requestJson<AssistantResponse>("/api/v1/assistants", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  regenerateAssistantToken: (assistantId: string) =>
    requestJson<AssistantResponse>(`/api/v1/assistants/${assistantId}/regenerate-token`, {
      method: "POST",
    }),

  getAssistantEmbed: (assistantId: string) =>
    requestJson<EmbedCodeResponse>(`/api/v1/assistants/${assistantId}/embed`),

  getPublicAssistant: (token: string) =>
    requestJson<PublicAssistantMetadataResponse>(
      `/api/v1/public/assistants/${encodeURIComponent(token)}`,
      { skipAuth: true }
    ),

  getPublicChatHistory: (token: string, visitorSessionId: string) =>
    requestJson<PublicChatHistoryResponse>(
      `/api/v1/public/assistants/${encodeURIComponent(token)}/history?visitor_session_id=${encodeURIComponent(visitorSessionId)}`,
      { skipAuth: true }
    ),

  askPublicAssistant: (
    token: string,
    payload: { question: string; visitor_session_id?: string }
  ) =>
    requestJson<PublicAskResponse>(
      `/api/v1/public/assistants/${encodeURIComponent(token)}/ask`,
      {
        method: "POST",
        body: JSON.stringify(payload),
        skipAuth: true,
      }
    ),
};
