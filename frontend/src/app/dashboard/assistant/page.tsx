"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { Bot, Code2, ExternalLink, KeyRound, Loader2, RefreshCw, Sparkles } from "lucide-react";
import Link from "next/link";
import { useId, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { DashboardShell } from "@/components/dashboard/dashboard-shell";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import { CopyButton } from "@/components/ui/copy-button";
import { ApiClientError, apiClient } from "@/lib/api/client";
import type { AssistantResponse } from "@/types/api";

const createAssistantSchema = z.object({
  name: z.string().trim().min(2, "Assistant name is required.").max(160),
  description: z.string().trim().max(500).optional(),
  welcome_message: z.string().trim().max(400).optional(),
});

type CreateAssistantValues = z.infer<typeof createAssistantSchema>;

export default function AssistantManagementPage() {
  const queryClient = useQueryClient();
  const [selectedAssistantId, setSelectedAssistantId] = useState<string | null>(null);
  const [embedTab, setEmbedTab] = useState<"iframe" | "javascript">("iframe");
  const [rotateTarget, setRotateTarget] = useState<AssistantResponse | null>(null);
  const [bannerMessage, setBannerMessage] = useState<string | null>(null);

  const nameId = useId();
  const descId = useId();
  const welcomeId = useId();

  const assistantsQuery = useQuery({
    queryKey: ["assistants"],
    queryFn: () => apiClient.listAssistants(),
  });

  const assistants = assistantsQuery.data?.items ?? [];
  const activeAssistant =
    assistants.find((a) => a.id === selectedAssistantId) ?? assistants[0] ?? null;

  const embedQuery = useQuery({
    queryKey: ["assistant-embed", activeAssistant?.id],
    queryFn: () => apiClient.getAssistantEmbed(activeAssistant!.id),
    enabled: Boolean(activeAssistant?.id),
  });

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors },
  } = useForm<CreateAssistantValues>({
    resolver: zodResolver(createAssistantSchema),
    defaultValues: {
      name: "",
      description: "",
      welcome_message:
        "Hello! Ask me anything about our organization's policies and documents.",
    },
  });

  const createMutation = useMutation({
    mutationFn: (values: CreateAssistantValues) => apiClient.createAssistant(values),
    onSuccess: async (created) => {
      setSelectedAssistantId(created.id);
      setBannerMessage(
        `Assistant "${created.name}" created with a secure cryptographic URL.`
      );
      reset();
      await queryClient.invalidateQueries({ queryKey: ["assistants"] });
      await queryClient.invalidateQueries({ queryKey: ["dashboard"] });
    },
  });

  const regenerateMutation = useMutation({
    mutationFn: (id: string) => apiClient.regenerateAssistantToken(id),
    onSuccess: async (updated) => {
      setRotateTarget(null);
      setBannerMessage(
        `Token rotated for "${updated.name}". Any previous assistant URLs are now invalid.`
      );
      await queryClient.invalidateQueries({ queryKey: ["assistants"] });
      await queryClient.invalidateQueries({
        queryKey: ["assistant-embed", updated.id],
      });
    },
  });

  return (
    <DashboardShell>
      <div className="space-y-6">
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 [text-wrap:balance]">
            Assistant & Embed Management
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Create organization assistants, copy visitor chat URLs, rotate opaque tokens, and embed widgets on external sites.
          </p>
        </div>

        {bannerMessage && (
          <motion.div
            initial={{ opacity: 0, y: -6 }}
            animate={{ opacity: 1, y: 0 }}
            role="status"
            className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"
          >
            {bannerMessage}
          </motion.div>
        )}

        <div className="grid gap-6 lg:grid-cols-12">
          {/* Create Assistant Form */}
          <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm lg:col-span-5">
            <div className="flex items-center gap-2.5">
              <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-50 text-brand-600">
                <Sparkles className="h-4.5 w-4.5" aria-hidden="true" />
              </div>
              <div>
                <h2 className="text-base font-semibold text-slate-900">
                  Create New Assistant
                </h2>
                <p className="text-xs text-slate-500">
                  Server-validated tokens never expose secrets or PDFs.
                </p>
              </div>
            </div>

            {createMutation.isError && (
              <div
                role="alert"
                className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800"
              >
                {createMutation.error instanceof ApiClientError
                  ? createAssistantErrorMessage(createMutation.error)
                  : "Failed to create assistant."}
              </div>
            )}

            <form
              onSubmit={handleSubmit((v) => createMutation.mutate(v))}
              noValidate
              className="mt-5 space-y-4"
            >
              <div>
                <label htmlFor={nameId} className="block text-sm font-medium text-slate-800">
                  Assistant name
                </label>
                <input
                  id={nameId}
                  type="text"
                  aria-invalid={Boolean(errors.name)}
                  {...register("name")}
                  placeholder="Scholarship & Admissions Guide"
                  className="mt-1.5 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-600"
                />
                {errors.name && (
                  <p className="mt-1 text-xs text-rose-600">{errors.name.message}</p>
                )}
              </div>

              <div>
                <label htmlFor={descId} className="block text-sm font-medium text-slate-800">
                  Description (optional)
                </label>
                <input
                  id={descId}
                  type="text"
                  {...register("description")}
                  placeholder="Evaluates scholarship eligibility and policy rules"
                  className="mt-1.5 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-600"
                />
              </div>

              <div>
                <label htmlFor={welcomeId} className="block text-sm font-medium text-slate-800">
                  Visitor welcome message
                </label>
                <textarea
                  id={welcomeId}
                  rows={3}
                  {...register("welcome_message")}
                  className="mt-1.5 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-600"
                />
              </div>

              <button
                type="submit"
                disabled={createMutation.isPending}
                className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-700 disabled:opacity-60"
              >
                {createMutation.isPending && (
                  <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                )}
                <span>
                  {createMutation.isPending ? "Generating secure token..." : "Generate Assistant URL"}
                </span>
              </button>
            </form>
          </section>

          {/* Active Assistant URL & Embed Code */}
          <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm lg:col-span-7">
            {assistantsQuery.isLoading ? (
              <div className="h-72 animate-pulse rounded-xl bg-slate-100" />
            ) : !activeAssistant ? (
              <div className="flex h-full flex-col items-center justify-center py-12 text-center">
                <Bot className="h-10 w-10 text-slate-400" aria-hidden="true" />
                <p className="mt-3 text-sm font-semibold text-slate-800">
                  No assistant generated yet
                </p>
                <p className="mt-1 max-w-sm text-xs text-slate-500">
                  Create your organization&apos;s assistant on the left to obtain a unique visitor
                  URL and iframe embed snippet.
                </p>
              </div>
            ) : (
              <motion.div
                key={activeAssistant.id + activeAssistant.token_rotated_at}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                className="space-y-5"
              >
                {assistants.length > 1 && (
                  <div className="flex flex-wrap gap-2 border-b border-slate-100 pb-4">
                    {assistants.map((a) => {
                      const isSelected = a.id === activeAssistant.id;
                      return (
                        <button
                          key={a.id}
                          type="button"
                          onClick={() => setSelectedAssistantId(a.id)}
                          className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-semibold transition ${
                            isSelected
                              ? "border-brand-600 bg-brand-50 text-brand-700"
                              : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                          }`}
                        >
                          <Bot className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>{a.name}</span>
                        </button>
                      );
                    })}
                  </div>
                )}

                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <h2 className="text-lg font-semibold text-slate-900">
                        {activeAssistant.name}
                      </h2>
                      <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700">
                        Active
                      </span>
                    </div>
                    {activeAssistant.description && (
                      <p className="mt-0.5 text-xs text-slate-500">
                        {activeAssistant.description}
                      </p>
                    )}
                  </div>
                </div>

                {/* Assistant URL Box */}
                <div className="rounded-xl border border-slate-200 bg-slate-50/80 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500">
                      <KeyRound className="h-3.5 w-3.5 text-brand-600" aria-hidden="true" />
                      Public Visitor URL
                    </span>
                    <div className="flex flex-wrap items-center gap-2">
                      <CopyButton value={activeAssistant.assistant_url} label="Copy URL" />
                      <Link
                        href={`/assistant/${activeAssistant.assistant_url.split("/assistant/").pop() ?? ""}`}
                        target="_blank"
                        className="inline-flex min-h-[36px] items-center gap-1.5 rounded-lg bg-brand-600 px-3.5 py-1.5 text-xs font-semibold text-white shadow-sm transition hover:bg-brand-700"
                      >
                        <span>Open Chat</span>
                        <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                      </Link>
                    </div>
                  </div>
                  <p className="mt-2.5 break-all rounded-lg border border-slate-200 bg-white px-3 py-2 font-mono text-xs text-slate-800 [overflow-wrap:anywhere]">
                    {activeAssistant.assistant_url}
                  </p>
                  <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
                    <span>Token prefix: {activeAssistant.token_prefix}</span>
                    <button
                      type="button"
                      onClick={() => setRotateTarget(activeAssistant)}
                      className="inline-flex items-center gap-1.5 font-medium text-rose-700 hover:underline"
                    >
                      <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Regenerate token</span>
                    </button>
                  </div>
                </div>

                {/* Embed Code Tabs */}
                {embedQuery.data && (
                  <div>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <Code2 className="h-4 w-4 text-brand-600" aria-hidden="true" />
                        <span className="text-sm font-semibold text-slate-900">
                          Website Embed Code
                        </span>
                      </div>
                      <div className="flex items-center gap-2">
                        <div className="inline-flex rounded-lg border border-slate-200 bg-slate-100 p-0.5 text-xs">
                          <button
                            type="button"
                            onClick={() => setEmbedTab("iframe")}
                            className={`rounded-md px-2.5 py-1 font-medium transition ${
                              embedTab === "iframe"
                                ? "bg-white text-slate-900 shadow-sm"
                                : "text-slate-600 hover:text-slate-900"
                            }`}
                          >
                            Iframe
                          </button>
                          <button
                            type="button"
                            onClick={() => setEmbedTab("javascript")}
                            className={`rounded-md px-2.5 py-1 font-medium transition ${
                              embedTab === "javascript"
                                ? "bg-white text-slate-900 shadow-sm"
                                : "text-slate-600 hover:text-slate-900"
                            }`}
                          >
                            JS Snippet
                          </button>
                        </div>
                        <CopyButton
                          value={
                            embedTab === "iframe"
                              ? embedQuery.data.iframe_code
                              : embedQuery.data.javascript_code
                          }
                          label="Copy Snippet"
                        />
                      </div>
                    </div>

                    <pre
                      tabIndex={0}
                      className="mt-2.5 overflow-x-auto rounded-xl bg-slate-950 p-4 font-mono text-xs leading-relaxed text-slate-100"
                    >
                      <code>
                        {embedTab === "iframe"
                          ? embedQuery.data.iframe_code
                          : embedQuery.data.javascript_code}
                      </code>
                    </pre>

                    <div className="mt-3 flex justify-end">
                      <Link
                        href={`/demo/external-embed?embedUrl=${encodeURIComponent(embedQuery.data.embed_url)}`}
                        className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand-600 hover:underline"
                      >
                        <span>Test in External Iframe Demo Page</span>
                        <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                      </Link>
                    </div>
                  </div>
                )}
              </motion.div>
            )}
          </section>
        </div>
      </div>

      <ConfirmDialog
        open={Boolean(rotateTarget)}
        title="Regenerate assistant token?"
        description="Rotating the token immediately invalidates the previous public assistant URL and any existing website embeds until updated."
        confirmLabel="Regenerate Token"
        isBusy={regenerateMutation.isPending}
        onCancel={() => setRotateTarget(null)}
        onConfirm={() => {
          if (rotateTarget) regenerateMutation.mutate(rotateTarget.id);
        }}
      />
    </DashboardShell>
  );
}

function createAssistantErrorMessage(err: ApiClientError): string {
  return err.message || "Failed to create assistant.";
}
