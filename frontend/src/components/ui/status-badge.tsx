import { AlertCircle, CheckCircle2, Clock, HelpCircle, Loader2 } from "lucide-react";

const STATUS_STYLES: Record<
  string,
  { bg: string; text: string; label: string; kind: "ok" | "spin" | "warn" | "err" | "wait" }
> = {
  indexed: {
    bg: "bg-emerald-50 border-emerald-200",
    text: "text-emerald-700",
    label: "Indexed",
    kind: "ok",
  },
  answered: {
    bg: "bg-emerald-50 border-emerald-200",
    text: "text-emerald-700",
    label: "Grounded Answer",
    kind: "ok",
  },
  processing: {
    bg: "bg-blue-50 border-blue-200",
    text: "text-blue-700",
    label: "Processing",
    kind: "spin",
  },
  running: {
    bg: "bg-blue-50 border-blue-200",
    text: "text-blue-700",
    label: "Running",
    kind: "spin",
  },
  queued: {
    bg: "bg-amber-50 border-amber-200",
    text: "text-amber-800",
    label: "Queued",
    kind: "wait",
  },
  needs_human_review: {
    bg: "bg-amber-50 border-amber-200",
    text: "text-amber-800",
    label: "Needs Review",
    kind: "warn",
  },
  insufficient_information: {
    bg: "bg-slate-100 border-slate-300",
    text: "text-slate-700",
    label: "Not in Knowledge Base",
    kind: "warn",
  },
  failed: {
    bg: "bg-rose-50 border-rose-200",
    text: "text-rose-700",
    label: "Failed",
    kind: "err",
  },
  error: {
    bg: "bg-rose-50 border-rose-200",
    text: "text-rose-700",
    label: "Error",
    kind: "err",
  },
};

export function StatusBadge({ status }: { status: string }) {
  const cfg = STATUS_STYLES[status] ?? {
    bg: "bg-slate-100 border-slate-200",
    text: "text-slate-700",
    label: status,
    kind: "wait" as const,
  };

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${cfg.bg} ${cfg.text}`}
    >
      {cfg.kind === "ok" && <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />}
      {cfg.kind === "spin" && <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />}
      {cfg.kind === "wait" && <Clock className="h-3.5 w-3.5" aria-hidden="true" />}
      {cfg.kind === "warn" && <HelpCircle className="h-3.5 w-3.5" aria-hidden="true" />}
      {cfg.kind === "err" && <AlertCircle className="h-3.5 w-3.5" aria-hidden="true" />}
      <span>{cfg.label}</span>
    </span>
  );
}
