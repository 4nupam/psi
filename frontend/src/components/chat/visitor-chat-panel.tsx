"use client";

import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion } from "framer-motion";
import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  ChevronDown,
  FileText,
  HelpCircle,
  Loader2,
  RotateCcw,
  Send,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { FormEvent, KeyboardEvent, useEffect, useId, useRef, useState } from "react";

import { StatusBadge } from "@/components/ui/status-badge";
import { ApiClientError, apiClient } from "@/lib/api/client";
import type {
  AggregatedDecisionOutcome,
  CitationRef,
  PublicAskResponse,
} from "@/types/api";

interface ChatMessage {
  id: string;
  role: "user" | "assistant" | "error";
  content: string;
  answer_status?: PublicAskResponse["answer_status"];
  citations?: CitationRef[];
  decision_summary?: AggregatedDecisionOutcome | null;
  missing_information?: string[];
  latency_ms?: number;
}

interface VisitorChatPanelProps {
  token: string;
  embedded?: boolean;
}

function getOrCreateSessionId(token: string): string {
  const storageKey = `psi_chat_session_${token.slice(0, 24)}`;
  if (typeof window === "undefined") return "";
  const existing = window.localStorage.getItem(storageKey);
  if (existing && existing.length >= 8) return existing;
  const created =
    typeof crypto !== "undefined" && "randomUUID" in crypto
      ? crypto.randomUUID()
      : `sess_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
  window.localStorage.setItem(storageKey, created);
  return created;
}

function rotateSessionId(token: string): string {
  const storageKey = `psi_chat_session_${token.slice(0, 24)}`;
  const created =
    typeof crypto !== "undefined" && "randomUUID" in crypto
      ? crypto.randomUUID()
      : `sess_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
  if (typeof window !== "undefined") {
    window.localStorage.setItem(storageKey, created);
  }
  return created;
}

export function VisitorChatPanel({ token, embedded = false }: VisitorChatPanelProps) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [question, setQuestion] = useState("");
  const [isAsking, setIsAsking] = useState(false);
  const [sessionId, setSessionId] = useState<string>("");
  const [historyHydrated, setHistoryHydrated] = useState(false);
  const [expandedDecisions, setExpandedDecisions] = useState<Record<string, boolean>>({});
  const bottomRef = useRef<HTMLDivElement>(null);
  const inputId = useId();

  useEffect(() => {
    setSessionId(getOrCreateSessionId(token));
    setHistoryHydrated(false);
  }, [token]);

  const metaQuery = useQuery({
    queryKey: ["public-assistant", token],
    queryFn: () => apiClient.getPublicAssistant(token),
    retry: false,
  });

  const historyQuery = useQuery({
    queryKey: ["public-assistant-history", token, sessionId],
    queryFn: () => apiClient.getPublicChatHistory(token, sessionId),
    enabled: Boolean(sessionId) && Boolean(metaQuery.data),
    staleTime: 0,
    retry: false,
  });

  useEffect(() => {
    if (historyQuery.data && !historyHydrated) {
      setMessages(
        historyQuery.data.messages.map((m) => ({
          id: m.id,
          role: m.role,
          content: m.content,
          answer_status: m.answer_status ?? undefined,
          citations: m.citations,
          decision_summary: m.decision_summary,
          missing_information: m.decision_summary?.missing_information ?? [],
        }))
      );
      setHistoryHydrated(true);
    }
  }, [historyQuery.data, historyHydrated]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isAsking]);

  const handleNewChat = () => {
    const nextId = rotateSessionId(token);
    setSessionId(nextId);
    setMessages([]);
    setExpandedDecisions({});
    setHistoryHydrated(true);
  };

  const submitQuestion = async () => {
    const trimmed = question.trim();
    if (!trimmed || isAsking) return;

    const activeSessionId = sessionId || getOrCreateSessionId(token);
    if (!sessionId && activeSessionId) setSessionId(activeSessionId);

    const userMsg: ChatMessage = {
      id: `u_${Date.now()}`,
      role: "user",
      content: trimmed,
    };
    setMessages((prev) => [...prev, userMsg]);
    setQuestion("");
    setIsAsking(true);

    try {
      const res = await apiClient.askPublicAssistant(token, {
        question: trimmed,
        visitor_session_id: activeSessionId,
      });
      setMessages((prev) => [
        ...prev,
        {
          id: `a_${Date.now()}`,
          role: "assistant",
          content: res.answer,
          answer_status: res.answer_status,
          citations: res.citations,
          decision_summary: res.decision_summary,
          missing_information: res.missing_information,
          latency_ms: res.latency_ms,
        },
      ]);
    } catch (err) {
      const msg =
        err instanceof ApiClientError
          ? err.message
          : "Unable to get a response right now. Please try again.";
      setMessages((prev) => [
        ...prev,
        {
          id: `e_${Date.now()}`,
          role: "error",
          content: msg,
        },
      ]);
    } finally {
      setIsAsking(false);
    }
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    void submitQuestion();
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.nativeEvent.isComposing) return;
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void submitQuestion();
    }
  };

  if (metaQuery.isLoading) {
    return (
      <div className="flex h-full min-h-[420px] items-center justify-center bg-white text-slate-600">
        <div className="flex items-center gap-2 text-sm">
          <Loader2 className="h-4 w-4 animate-spin text-brand-600" aria-hidden="true" />
          <span>Connecting to assistant...</span>
        </div>
      </div>
    );
  }

  if (metaQuery.isError || !metaQuery.data) {
    return (
      <div className="flex h-full min-h-[420px] flex-col items-center justify-center bg-white p-6 text-center">
        <AlertTriangle className="h-10 w-10 text-rose-500" aria-hidden="true" />
        <h1 className="mt-3 text-lg font-semibold text-slate-900">
          Assistant Unavailable
        </h1>
        <p className="mt-1 max-w-sm text-sm text-slate-600">
          {metaQuery.error instanceof ApiClientError
            ? metaQuery.error.message
            : "This assistant URL is invalid or has been rotated."}
        </p>
      </div>
    );
  }

  const meta = metaQuery.data;

  return (
    <div
      className={`flex flex-col bg-white ${
        embedded
          ? "h-screen"
          : "mx-auto h-[calc(100vh-3rem)] max-w-3xl overflow-hidden rounded-2xl border border-slate-200 shadow-lg"
      }`}
    >
      {/* Header */}
      <header className="flex items-center justify-between border-b border-slate-200 bg-gradient-to-r from-white to-slate-50 px-5 py-3.5">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-600 text-white shadow-sm">
            <Bot className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <h1 className="text-sm font-semibold text-slate-900">{meta.assistant_name}</h1>
            <p className="text-xs text-slate-500">{meta.organization_name}</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <span className="hidden items-center gap-1 rounded-full border border-brand-100 bg-brand-50 px-2.5 py-1 text-[11px] font-medium text-brand-700 sm:inline-flex">
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
            Grounded AI
          </span>
          <button
            type="button"
            onClick={handleNewChat}
            title="Start a new conversation"
            className="inline-flex min-h-[32px] items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 transition hover:bg-slate-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-600"
          >
            <RotateCcw className="h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
            <span>New chat</span>
          </button>
        </div>
      </header>

      {/* Messages */}
      <div className="flex-1 space-y-4 overflow-y-auto bg-slate-50/40 px-4 py-5 sm:px-6">
        <div className="rounded-2xl border border-slate-200 bg-white p-4 text-sm text-slate-700 shadow-sm">
          {meta.welcome_message}
        </div>

        {historyQuery.isLoading && messages.length === 0 && (
          <div className="flex items-center gap-2 text-xs text-slate-500">
            <Loader2 className="h-3.5 w-3.5 animate-spin text-brand-600" aria-hidden="true" />
            <span>Restoring conversation...</span>
          </div>
        )}

        <AnimatePresence initial={false}>
          {messages.map((msg) => (
            <motion.div
              key={msg.id}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.2 }}
              className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
            >
              {msg.role === "user" && (
                <div className="max-w-[85%] rounded-2xl rounded-br-sm bg-brand-600 px-4 py-3 text-sm text-white shadow-sm">
                  {msg.content}
                </div>
              )}

              {msg.role === "error" && (
                <div
                  role="alert"
                  className="max-w-[90%] rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800"
                >
                  {msg.content}
                </div>
              )}

              {msg.role === "assistant" && (
                <div className="w-full max-w-[95%] space-y-3 rounded-2xl rounded-bl-sm border border-slate-200 bg-white p-4 shadow-sm">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    {msg.answer_status && <StatusBadge status={msg.answer_status} />}
                    {typeof msg.latency_ms === "number" && (
                      <span className="text-[11px] text-slate-400">
                        {msg.latency_ms} ms
                      </span>
                    )}
                  </div>

                  <p className="whitespace-pre-wrap text-sm leading-relaxed text-slate-800">
                    {msg.content}
                  </p>

                  {msg.missing_information && msg.missing_information.length > 0 && (
                    <div className="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
                      <strong>Missing details:</strong>{" "}
                      {msg.missing_information.join(", ")}
                    </div>
                  )}

                  {/* System 1 Decision Summary */}
                  {msg.decision_summary &&
                    msg.decision_summary.decisions.length > 0 && (
                      <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
                        <button
                          type="button"
                          aria-expanded={Boolean(expandedDecisions[msg.id])}
                          onClick={() =>
                            setExpandedDecisions((prev) => ({
                              ...prev,
                              [msg.id]: !prev[msg.id],
                            }))
                          }
                          className="flex w-full items-center justify-between text-left text-xs font-semibold text-slate-800"
                        >
                          <span className="inline-flex items-center gap-1.5">
                            <Sparkles className="h-3.5 w-3.5 text-brand-600" aria-hidden="true" />
                            System 1 Decision Outcome:{" "}
                            <span className="uppercase text-brand-700">
                              {msg.decision_summary.overall_outcome}
                            </span>{" "}
                            ({msg.decision_summary.decisions.length} checks)
                          </span>
                          <ChevronDown
                            className={`h-4 w-4 transition-transform ${
                              expandedDecisions[msg.id] ? "rotate-180" : ""
                            }`}
                            aria-hidden="true"
                          />
                        </button>

                        {expandedDecisions[msg.id] && (
                          <div className="mt-3 space-y-2 border-t border-slate-200 pt-2.5">
                            <p className="text-xs text-slate-600">
                              {msg.decision_summary.summary_text}
                            </p>
                            {msg.decision_summary.decisions.map((d) => (
                              <div
                                key={d.decision_id}
                                className="rounded-lg border border-slate-200 bg-white p-2.5 text-xs"
                              >
                                <div className="flex flex-wrap items-center justify-between gap-2">
                                  <span className="font-semibold text-slate-900">
                                    {d.decision_name}
                                  </span>
                                  <div className="flex items-center gap-1.5">
                                    <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] uppercase text-slate-600">
                                      {d.decision_type}
                                    </span>
                                    <span className="inline-flex items-center gap-1 rounded bg-brand-50 px-1.5 py-0.5 font-semibold text-brand-700">
                                      {d.status === "decided" ? (
                                        <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                                      ) : (
                                        <HelpCircle className="h-3 w-3" aria-hidden="true" />
                                      )}
                                      {d.result === null ? "indeterminate" : String(d.result)}
                                    </span>
                                  </div>
                                </div>
                                <p className="mt-1 text-slate-600">{d.explanation}</p>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    )}

                  {/* Validated Citations */}
                  {msg.citations && msg.citations.length > 0 && (
                    <div className="border-t border-slate-100 pt-2.5">
                      <p className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                        Verified Sources
                      </p>
                      <div className="mt-1.5 flex flex-wrap gap-2">
                        {msg.citations.map((cit, idx) => (
                          <span
                            key={`${cit.document_name}-${cit.page_number}-${idx}`}
                            title={cit.snippet}
                            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700"
                          >
                            <FileText className="h-3.5 w-3.5 text-brand-600" aria-hidden="true" />
                            <span>
                              {cit.document_name} — Page {cit.page_number}
                            </span>
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </motion.div>
          ))}
        </AnimatePresence>

        {isAsking && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            className="flex items-center gap-2 text-xs text-slate-500"
          >
            <Loader2 className="h-4 w-4 animate-spin text-brand-600" aria-hidden="true" />
            <span>Retrieving knowledge & running System 1 decisions...</span>
          </motion.div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* Input Form */}
      <form onSubmit={handleSubmit} className="border-t border-slate-200 bg-white p-3 sm:p-4">
        <label htmlFor={inputId} className="sr-only">
          Ask a question
        </label>
        <div className="flex items-end gap-2">
          <textarea
            id={inputId}
            rows={2}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask a question about policies, procedures, or eligibility..."
            className="flex-1 resize-none rounded-xl border border-slate-300 bg-slate-50/50 px-3.5 py-2.5 text-sm text-slate-900 focus:bg-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-600"
          />
          <button
            type="submit"
            disabled={isAsking || !question.trim()}
            aria-label="Send question"
            className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center gap-1.5 rounded-xl bg-brand-600 px-4 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-700 disabled:opacity-50"
          >
            <Send className="h-4 w-4" aria-hidden="true" />
            <span className="hidden sm:inline">Ask</span>
          </button>
        </div>
      </form>
    </div>
  );
}
