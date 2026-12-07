"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import {
  AlertCircle,
  CheckCircle2,
  FileText,
  Loader2,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { ChangeEvent, DragEvent, useId, useRef, useState } from "react";

import { DashboardShell } from "@/components/dashboard/dashboard-shell";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { StatusBadge } from "@/components/ui/status-badge";
import { ApiClientError, apiClient, uploadPdfWithProgress } from "@/lib/api/client";
import type { DocumentResponse } from "@/types/api";

const STAGE_LABELS: Record<string, string> = {
  queued: "Queued for worker...",
  extracting_text: "Extracting pages with PyMuPDF...",
  chunking: "Creating page-aware chunks...",
  generating_embeddings: "Generating BGE embeddings...",
  indexing_vectors: "Indexing vectors in pgvector...",
  completed: "Indexed and searchable",
  failed: "Processing failed",
};

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export default function KnowledgeBasePage() {
  const queryClient = useQueryClient();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const fileInputId = useId();

  const [page, setPage] = useState(1);
  const [isDragOver, setIsDragOver] = useState(false);
  const [uploadState, setUploadState] = useState<{
    status: "idle" | "uploading" | "success" | "error";
    filename?: string;
    progress: number;
    message?: string;
  }>({ status: "idle", progress: 0 });
  const [deleteTarget, setDeleteTarget] = useState<DocumentResponse | null>(null);

  const docsQuery = useQuery({
    queryKey: ["documents", page],
    queryFn: () => apiClient.listDocuments(page, 10),
    refetchInterval: (query) => {
      const items = query.state.data?.items ?? [];
      const hasActive = items.some((d) =>
        ["uploaded", "queued", "processing"].includes(d.status)
      );
      return hasActive ? 1200 : false;
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (docId: string) => apiClient.deleteDocument(docId),
    onSuccess: async () => {
      setDeleteTarget(null);
      await queryClient.invalidateQueries({ queryKey: ["documents"] });
      await queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  const handleFileUpload = async (file: File) => {
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setUploadState({
        status: "error",
        filename: file.name,
        progress: 0,
        message: "Only .pdf files are supported.",
      });
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      setUploadState({
        status: "error",
        filename: file.name,
        progress: 0,
        message: "PDF exceeds the mandatory 10 MB maximum file size.",
      });
      return;
    }

    setUploadState({
      status: "uploading",
      filename: file.name,
      progress: 0,
      message: "Uploading PDF to private tenant storage...",
    });

    try {
      const res = await uploadPdfWithProgress(file, (pct) => {
        setUploadState((prev) => ({ ...prev, progress: pct }));
      });
      setUploadState({
        status: "success",
        filename: res.document.original_filename,
        progress: 100,
        message: `Uploaded (${res.document.page_count} pages) and queued for embedding.`,
      });
      await queryClient.invalidateQueries({ queryKey: ["documents"] });
      await queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    } catch (err) {
      const msg =
        err instanceof ApiClientError
          ? err.message
          : "Failed to upload PDF. Please try again.";
      setUploadState({
        status: "error",
        filename: file.name,
        progress: 0,
        message: msg,
      });
    }
  };

  const onDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setIsDragOver(false);
    const file = e.dataTransfer.files[0];
    if (file) void handleFileUpload(file);
  };

  const onFileInputChange = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) void handleFileUpload(file);
    e.target.value = "";
  };

  const docs = docsQuery.data;
  const quotaReached = docs ? docs.total >= docs.max_documents : false;
  const quotaPct = docs
    ? Math.min(100, Math.round((docs.total / Math.max(1, docs.max_documents)) * 100))
    : 0;

  return (
    <DashboardShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 [text-wrap:balance]">
              Knowledge Base
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Mandatory limits: up to 10 PDFs per organization, 20 pages per PDF, and 10 MB per file.
            </p>
          </div>
          {docs && (
            <div className="min-w-[200px] rounded-xl border border-slate-200 bg-slate-50 px-4 py-3">
              <div className="flex items-center justify-between text-xs font-medium text-slate-600">
                <span>Storage Quota</span>
                <span className={quotaReached ? "font-bold text-rose-600" : "font-bold text-slate-900"}>
                  {docs.total} / {docs.max_documents} PDFs
                </span>
              </div>
              <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-200">
                <div
                  className={`h-full rounded-full transition-all ${
                    quotaReached ? "bg-rose-600" : "bg-brand-600"
                  }`}
                  style={{ width: `${quotaPct}%` }}
                />
              </div>
            </div>
          )}
        </div>

        {/* Drag and Drop PDF Upload Zone */}
        <motion.div
          animate={{
            scale: isDragOver ? 1.01 : 1,
            borderColor: isDragOver ? "#2652dc" : "#cbd5e1",
          }}
          transition={{ duration: 0.16 }}
          onDragOver={(e) => {
            e.preventDefault();
            setIsDragOver(true);
          }}
          onDragLeave={() => setIsDragOver(false)}
          onDrop={onDrop}
          className={`rounded-2xl border-2 border-dashed p-8 text-center shadow-sm transition-colors ${
            isDragOver ? "bg-brand-50/70" : "bg-white"
          }`}
        >
          <input
            ref={fileInputRef}
            id={fileInputId}
            type="file"
            accept="application/pdf,.pdf"
            onChange={onFileInputChange}
            className="sr-only"
          />
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-50 text-brand-600">
            <UploadCloud className="h-7 w-7" aria-hidden="true" />
          </div>
          <p className="mt-4 text-sm font-semibold text-slate-900">
            Drag and drop a PDF document here, or browse from disk
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Pages are parsed with PyMuPDF, split with page provenance, and indexed into pgvector.
          </p>
          <button
            type="button"
            onClick={() => fileInputRef.current?.click()}
            disabled={uploadState.status === "uploading" || quotaReached}
            className="mt-4 inline-flex items-center gap-2 rounded-xl bg-brand-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <FileText className="h-4 w-4" aria-hidden="true" />
            <span>{quotaReached ? "10-Document Limit Reached" : "Choose PDF"}</span>
          </button>

          <AnimatePresence mode="wait">
            {uploadState.status !== "idle" && (
              <motion.div
                key={uploadState.status + (uploadState.filename ?? "")}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
                className="mx-auto mt-5 max-w-lg text-left"
              >
                {uploadState.status === "uploading" && (
                  <div className="rounded-xl border border-brand-100 bg-brand-50 p-3.5">
                    <div className="flex items-center justify-between text-xs font-medium text-brand-700">
                      <span className="truncate">{uploadState.filename}</span>
                      <span>{uploadState.progress}%</span>
                    </div>
                    <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-brand-100">
                      <motion.div
                        className="h-full bg-brand-600"
                        initial={{ width: 0 }}
                        animate={{ width: `${uploadState.progress}%` }}
                        transition={{ duration: 0.15 }}
                      />
                    </div>
                  </div>
                )}

                {uploadState.status === "success" && (
                  <div
                    role="status"
                    className="flex items-center gap-2.5 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"
                  >
                    <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
                    <span>
                      <strong>{uploadState.filename}:</strong> {uploadState.message}
                    </span>
                  </div>
                )}

                {uploadState.status === "error" && (
                  <div
                    role="alert"
                    className="flex items-center gap-2.5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800"
                  >
                    <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
                    <span>{uploadState.message}</span>
                  </div>
                )}
              </motion.div>
            )}
          </AnimatePresence>
        </motion.div>

        {/* Document List & Live Worker Progress */}
        <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div className="flex items-center justify-between border-b border-slate-100 pb-4">
            <h2 className="text-base font-semibold text-slate-900">Uploaded Documents</h2>
            {docsQuery.isFetching && (
              <span className="inline-flex items-center gap-1.5 text-xs text-slate-500">
                <Loader2 className="h-3.5 w-3.5 animate-spin text-brand-600" aria-hidden="true" />
                Syncing status
              </span>
            )}
          </div>

          {docsQuery.isLoading && (
            <div className="mt-4 space-y-3">
              {[1, 2, 3].map((n) => (
                <div key={n} className="h-16 animate-pulse rounded-xl bg-slate-100" />
              ))}
            </div>
          )}

          {docs && docs.items.length === 0 && (
            <div className="mt-6 rounded-xl border border-dashed border-slate-200 py-12 text-center">
              <FileText className="mx-auto h-8 w-8 text-slate-400" aria-hidden="true" />
              <p className="mt-2 text-sm font-medium text-slate-700">No PDFs uploaded yet</p>
              <p className="mt-1 text-xs text-slate-500">
                Upload your organization&apos;s policies or manuals above to start indexing.
              </p>
            </div>
          )}

          {docs && docs.items.length > 0 && (
            <div className="mt-4 space-y-3">
              <AnimatePresence>
                {docs.items.map((doc) => {
                  const job = doc.latest_job;
                  const activeProcessing = ["uploaded", "queued", "processing"].includes(
                    doc.status
                  );
                  return (
                    <motion.div
                      key={doc.id}
                      layout
                      initial={{ opacity: 0, y: 6 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0 }}
                      className="rounded-xl border border-slate-200 bg-slate-50/40 p-4 transition hover:border-slate-300 hover:bg-white"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <div className="flex min-w-0 flex-1 items-start gap-3">
                          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-brand-600">
                            <FileText className="h-5 w-5" aria-hidden="true" />
                          </div>
                          <div className="min-w-0">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="truncate font-semibold text-slate-900">
                                {doc.original_filename}
                              </span>
                              <StatusBadge status={doc.status} />
                            </div>
                            <p className="mt-1 text-xs text-slate-500">
                              {doc.page_count} page{doc.page_count === 1 ? "" : "s"} ·{" "}
                              {formatBytes(doc.file_size_bytes)} · Uploaded{" "}
                              {new Date(doc.created_at).toLocaleString()}
                            </p>
                          </div>
                        </div>

                        <button
                          type="button"
                          onClick={() => setDeleteTarget(doc)}
                          aria-label={`Delete ${doc.original_filename}`}
                          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-600 transition hover:border-rose-200 hover:bg-rose-50 hover:text-rose-700"
                        >
                          <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>Delete</span>
                        </button>
                      </div>

                      {activeProcessing && job && (
                        <div className="mt-3 rounded-lg border border-blue-100 bg-blue-50/60 p-3">
                          <div className="flex items-center justify-between text-xs font-medium text-blue-900">
                            <span>{STAGE_LABELS[job.stage] ?? job.stage}</span>
                            <span>{job.progress_pct}%</span>
                          </div>
                          <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-blue-100">
                            <motion.div
                              className="h-full bg-brand-600"
                              animate={{ width: `${job.progress_pct}%` }}
                              transition={{ duration: 0.25 }}
                            />
                          </div>
                        </div>
                      )}

                      {doc.status === "failed" && doc.error_message && (
                        <p className="mt-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
                          {doc.error_message}
                        </p>
                      )}
                    </motion.div>
                  );
                })}
              </AnimatePresence>

              {docs.total > docs.page_size && (
                <div className="flex items-center justify-between pt-3 text-xs text-slate-600">
                  <button
                    type="button"
                    disabled={page <= 1}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    className="rounded-lg border border-slate-200 px-3 py-1.5 disabled:opacity-50"
                  >
                    Previous
                  </button>
                  <span>
                    Page {docs.page} of {Math.ceil(docs.total / docs.page_size)}
                  </span>
                  <button
                    type="button"
                    disabled={page * docs.page_size >= docs.total}
                    onClick={() => setPage((p) => p + 1)}
                    className="rounded-lg border border-slate-200 px-3 py-1.5 disabled:opacity-50"
                  >
                    Next
                  </button>
                </div>
              )}
            </div>
          )}
        </section>
      </div>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete document?"
        description={`Removing "${deleteTarget?.original_filename ?? ""}" permanently deletes its private PDF file, extracted chunks, and vector embeddings.`}
        confirmLabel="Delete PDF"
        isBusy={deleteMutation.isPending}
        onCancel={() => setDeleteTarget(null)}
        onConfirm={() => {
          if (deleteTarget) deleteMutation.mutate(deleteTarget.id);
        }}
      />
    </DashboardShell>
  );
}
