"use client";

import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  Bot,
  CheckCircle2,
  FileText,
  HelpCircle,
  MessageSquare,
  Sparkles,
} from "lucide-react";
import Link from "next/link";

import { DashboardShell } from "@/components/dashboard/dashboard-shell";
import { StatusBadge } from "@/components/ui/status-badge";
import { apiClient } from "@/lib/api/client";

export default function DashboardOverviewPage() {
  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => apiClient.dashboard(),
  });

  const quotaPct = data
    ? Math.min(100, Math.round((data.documents_total / Math.max(1, data.max_documents)) * 100))
    : 0;

  return (
    <DashboardShell>
      <div className="space-y-8">
        {/* Hero Header */}
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <div>
            <div className="inline-flex items-center gap-1.5 rounded-full bg-brand-50 px-2.5 py-0.5 text-xs font-semibold text-brand-700">
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Multi-Tenant Control Plane</span>
            </div>
            <h1 className="mt-2 text-2xl font-bold tracking-tight text-slate-900 [text-wrap:balance]">
              {data ? `${data.organization_name} Overview` : "Organization Overview"}
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Track knowledge base indexing capacity, assistant deployments, and live visitor queries.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link
              href="/dashboard/knowledge-base"
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 transition hover:bg-slate-50"
            >
              <FileText className="h-4 w-4 text-slate-500" aria-hidden="true" />
              <span>Upload PDFs</span>
            </Link>
            <Link
              href="/dashboard/assistant"
              className="inline-flex items-center gap-1.5 rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-700"
            >
              <Bot className="h-4 w-4" aria-hidden="true" />
              <span>Manage Assistants</span>
              <ArrowUpRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </div>
        </div>

        {isLoading && (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[1, 2, 3, 4].map((n) => (
              <div
                key={n}
                className="h-32 animate-pulse rounded-2xl border border-slate-200 bg-white"
              />
            ))}
          </div>
        )}

        {isError && (
          <div
            role="alert"
            className="rounded-2xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-800"
          >
            {error instanceof Error ? error.message : "Failed to load dashboard summary."}
          </div>
        )}

        {data && (
          <>
            {/* KPI Grid */}
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <motion.div
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    PDF Quota
                  </span>
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-50 text-brand-600">
                    <FileText className="h-4 w-4" aria-hidden="true" />
                  </div>
                </div>
                <p className="mt-3 text-2xl font-bold text-slate-900">
                  {data.documents_total}{" "}
                  <span className="text-sm font-medium text-slate-500">
                    / {data.max_documents}
                  </span>
                </p>
                <div className="mt-2.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                  <div
                    className="h-full rounded-full bg-brand-600 transition-all"
                    style={{ width: `${quotaPct}%` }}
                  />
                </div>
                <p className="mt-2 text-xs text-slate-500">
                  {data.documents_indexed} indexed · {data.documents_processing} active
                </p>
              </motion.div>

              <motion.div
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.04 }}
                className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Active Assistants
                  </span>
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
                    <Bot className="h-4 w-4" aria-hidden="true" />
                  </div>
                </div>
                <p className="mt-3 text-2xl font-bold text-slate-900">{data.assistants_count}</p>
                <p className="mt-2 text-xs text-slate-500">
                  Unique public & iframe endpoints live
                </p>
                <Link
                  href="/dashboard/assistant"
                  className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-brand-600 hover:underline"
                >
                  <span>View embed codes</span>
                  <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
                </Link>
              </motion.div>

              <motion.div
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.08 }}
                className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Questions Asked
                  </span>
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-sky-50 text-sky-600">
                    <MessageSquare className="h-4 w-4" aria-hidden="true" />
                  </div>
                </div>
                <p className="mt-3 text-2xl font-bold text-slate-900">
                  {data.usage.total_asked}
                </p>
                <p className="mt-2 text-xs text-slate-500">
                  Avg response time:{" "}
                  <strong className="font-semibold text-slate-700">
                    {data.usage.avg_latency_ms} ms
                  </strong>
                </p>
              </motion.div>

              <motion.div
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.12 }}
                className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Grounded / Review
                  </span>
                  <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-50 text-emerald-600">
                    <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                  </div>
                </div>
                <p className="mt-3 text-2xl font-bold text-slate-900">
                  {data.usage.answered}{" "}
                  <span className="text-sm font-medium text-amber-700">
                    / {data.usage.needs_human_review} review
                  </span>
                </p>
                <p className="mt-2 text-xs text-slate-500">
                  {data.usage.insufficient_information} not in KB · {data.usage.error} errors
                </p>
              </motion.div>
            </div>

            {data.documents_failed > 0 && (
              <div className="flex items-center gap-3 rounded-2xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
                <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
                <span>
                  {data.documents_failed} document(s) failed indexing. Review details in the{" "}
                  <Link href="/dashboard/knowledge-base" className="font-semibold underline">
                    Knowledge Base
                  </Link>
                  .
                </span>
              </div>
            )}

            {/* Activity Table */}
            <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 px-6 py-4">
                <div className="flex items-center gap-2">
                  <Activity className="h-4 w-4 text-brand-600" aria-hidden="true" />
                  <h2 className="text-base font-semibold text-slate-900">
                    Recent Assistant Activity
                  </h2>
                </div>
                <span className="text-xs text-slate-500">
                  Latest 10 visitor interactions across your assistants
                </span>
              </div>

              {data.usage.recent_logs.length === 0 ? (
                <div className="m-6 flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 py-12 text-center">
                  <HelpCircle className="h-8 w-8 text-slate-400" aria-hidden="true" />
                  <p className="mt-2 text-sm font-medium text-slate-700">
                    No visitor questions recorded yet
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    Upload PDFs, create an assistant, and test your public chat URL.
                  </p>
                </div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="bg-slate-50/80">
                      <tr className="border-b border-slate-200 text-xs font-semibold uppercase tracking-wide text-slate-500">
                        <th scope="col" className="px-6 py-3">Assistant</th>
                        <th scope="col" className="px-4 py-3">Question Type</th>
                        <th scope="col" className="px-4 py-3">Status</th>
                        <th scope="col" className="px-4 py-3">Decisions</th>
                        <th scope="col" className="px-4 py-3">Latency</th>
                        <th scope="col" className="px-6 py-3">Time</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {data.usage.recent_logs.map((log) => (
                        <tr key={log.id} className="transition hover:bg-slate-50/70">
                          <td className="px-6 py-3.5">
                            <span className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-800">
                              <Bot className="h-3.5 w-3.5 text-brand-600" aria-hidden="true" />
                              <span>{log.assistant_name ?? "Unknown Assistant"}</span>
                            </span>
                          </td>
                          <td className="px-4 py-3.5 font-medium capitalize text-slate-700">
                            {log.question_type.replaceAll("_", " ")}
                          </td>
                          <td className="px-4 py-3.5">
                            <StatusBadge status={log.answer_status} />
                          </td>
                          <td className="px-4 py-3.5 text-slate-600">{log.decision_count}</td>
                          <td className="px-4 py-3.5 font-mono text-xs text-slate-600">
                            {log.latency_ms} ms
                          </td>
                          <td className="px-6 py-3.5 text-xs text-slate-500">
                            {new Date(log.created_at).toLocaleString()}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </>
        )}
      </div>
    </DashboardShell>
  );
}
