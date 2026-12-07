"use client";

import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { AlertTriangle, Bot, CheckCircle2, FileText, HelpCircle, MessageSquare } from "lucide-react";
import Link from "next/link";

import { DashboardShell } from "@/components/dashboard/dashboard-shell";
import { StatusBadge } from "@/components/ui/status-badge";
import { apiClient } from "@/lib/api/client";

export default function DashboardOverviewPage() {
  const { data, isLoading, isError, error } = useQuery({
    queryKey: ["dashboard"],
    queryFn: () => apiClient.dashboard(),
  });

  return (
    <DashboardShell>
      <div className="space-y-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900">
              Organization Overview
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Monitor knowledge base capacity, indexing health, and visitor assistant activity.
            </p>
          </div>
          <div className="flex gap-3">
            <Link
              href="/dashboard/knowledge-base"
              className="rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            >
              Upload PDFs
            </Link>
            <Link
              href="/dashboard/assistant"
              className="rounded-xl bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700"
            >
              Manage Assistant
            </Link>
          </div>
        </div>

        {isLoading && (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[1, 2, 3, 4].map((n) => (
              <div
                key={n}
                className="h-28 animate-pulse rounded-2xl border border-slate-200 bg-white"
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
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <motion.div
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <div className="flex items-center justify-between text-slate-500">
                  <span className="text-xs font-medium uppercase tracking-wide">
                    PDF Quota
                  </span>
                  <FileText className="h-4 w-4 text-brand-600" aria-hidden="true" />
                </div>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {data.documents_total}{" "}
                  <span className="text-sm font-normal text-slate-500">
                    / {data.max_documents}
                  </span>
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  {data.documents_indexed} indexed · {data.documents_processing} processing
                </p>
              </motion.div>

              <motion.div
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.04 }}
                className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <div className="flex items-center justify-between text-slate-500">
                  <span className="text-xs font-medium uppercase tracking-wide">
                    Active Assistants
                  </span>
                  <Bot className="h-4 w-4 text-brand-600" aria-hidden="true" />
                </div>
                <p className="mt-2 text-2xl font-bold text-slate-900">{data.assistants_count}</p>
                <p className="mt-1 text-xs text-slate-500">
                  Public embeddable endpoints ready
                </p>
              </motion.div>

              <motion.div
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.08 }}
                className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <div className="flex items-center justify-between text-slate-500">
                  <span className="text-xs font-medium uppercase tracking-wide">
                    Questions Asked
                  </span>
                  <MessageSquare className="h-4 w-4 text-brand-600" aria-hidden="true" />
                </div>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {data.usage.total_asked}
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  Avg latency {data.usage.avg_latency_ms} ms
                </p>
              </motion.div>

              <motion.div
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.12 }}
                className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                <div className="flex items-center justify-between text-slate-500">
                  <span className="text-xs font-medium uppercase tracking-wide">
                    Grounded / Review
                  </span>
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                </div>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {data.usage.answered}{" "}
                  <span className="text-sm font-normal text-amber-700">
                    / {data.usage.needs_human_review} review
                  </span>
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  {data.usage.insufficient_information} insufficient info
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

            <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold text-slate-900">
                  Recent Assistant Activity
                </h2>
                <span className="text-xs text-slate-500">
                  Showing up to 10 most recent queries
                </span>
              </div>

              {data.usage.recent_logs.length === 0 ? (
                <div className="mt-6 flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 py-10 text-center">
                  <HelpCircle className="h-8 w-8 text-slate-400" aria-hidden="true" />
                  <p className="mt-2 text-sm font-medium text-slate-700">
                    No visitor questions recorded yet
                  </p>
                  <p className="mt-1 text-xs text-slate-500">
                    Upload PDFs, create an assistant, and test your public chat URL.
                  </p>
                </div>
              ) : (
                <div className="mt-4 overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead>
                      <tr className="border-b border-slate-200 text-xs uppercase text-slate-500">
                        <th scope="col" className="py-2.5 pr-4">Assistant</th>
                        <th scope="col" className="py-2.5 pr-4">Question Type</th>
                        <th scope="col" className="py-2.5 pr-4">Status</th>
                        <th scope="col" className="py-2.5 pr-4">Decisions</th>
                        <th scope="col" className="py-2.5 pr-4">Latency</th>
                        <th scope="col" className="py-2.5">Time</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {data.usage.recent_logs.map((log) => (
                        <tr key={log.id}>
                          <td className="py-3 pr-4 font-semibold text-slate-900">
                            {log.assistant_name ?? "Unknown Assistant"}
                          </td>
                          <td className="py-3 pr-4 font-medium text-slate-700">
                            {log.question_type.replaceAll("_", " ")}
                          </td>
                          <td className="py-3 pr-4">
                            <StatusBadge status={log.answer_status} />
                          </td>
                          <td className="py-3 pr-4 text-slate-600">{log.decision_count}</td>
                          <td className="py-3 pr-4 text-slate-600">{log.latency_ms} ms</td>
                          <td className="py-3 text-xs text-slate-500">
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
