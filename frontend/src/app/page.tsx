import Link from "next/link";
import { ArrowRight, BrainCircuit, FileCheck2, ShieldCheck } from "lucide-react";

export default function HomePage() {
  return (
    <main className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <div className="flex items-center gap-2 font-semibold tracking-tight">
            <BrainCircuit className="h-6 w-6 text-brand-600" />
            <span>DecisionKB</span>
          </div>
          <div className="flex items-center gap-3 text-sm font-medium">
            <Link
              href="/login"
              className="rounded-lg px-3.5 py-2 text-slate-700 hover:bg-slate-100"
            >
              Sign in
            </Link>
            <Link
              href="/register"
              className="rounded-lg bg-brand-600 px-4 py-2 text-white hover:bg-brand-700"
            >
              Create organization
            </Link>
          </div>
        </div>
      </header>

      <section className="mx-auto max-w-5xl px-6 py-20 text-center">
        <span className="inline-flex items-center gap-2 rounded-full border border-brand-100 bg-brand-50 px-3.5 py-1 text-xs font-medium text-brand-700">
          Multi-Tenant RAG + Gemini LLM + Laya System 1 Decisions
        </span>
        <h1 className="mt-6 text-4xl font-bold tracking-tight text-slate-900 sm:text-5xl">
          Turn internal PDF policies into grounded, decision-aware AI assistants
        </h1>
        <p className="mx-auto mt-5 max-w-2xl text-lg text-slate-600">
          Upload your organization&apos;s documents, index page-level knowledge into PostgreSQL
          pgvector, and embed a secure assistant URL that evaluates structured eligibility and
          policy choices with real citations.
        </p>

        <div className="mt-9 flex flex-wrap justify-center gap-4">
          <Link
            href="/register"
            className="inline-flex items-center gap-2 rounded-xl bg-brand-600 px-6 py-3 text-sm font-semibold text-white shadow-sm hover:bg-brand-700"
          >
            Get started
            <ArrowRight className="h-4 w-4" />
          </Link>
          <Link
            href="/demo/external-embed"
            className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-6 py-3 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          >
            View iframe embed demo
          </Link>
        </div>

        <div className="mt-16 grid gap-6 text-left sm:grid-cols-3">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <ShieldCheck className="h-6 w-6 text-brand-600" />
            <h2 className="mt-4 font-semibold text-slate-900">Strict Tenant Isolation</h2>
            <p className="mt-2 text-sm text-slate-600">
              Organization-scoped SQL queries, Row-Level Security, and opaque assistant tokens
              keep every knowledge base isolated.
            </p>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <BrainCircuit className="h-6 w-6 text-brand-600" />
            <h2 className="mt-4 font-semibold text-slate-900">System 1 + LLM Collaboration</h2>
            <p className="mt-2 text-sm text-slate-600">
              Gemini decomposes multi-condition queries while Laya System 1 models evaluate
              independent Choice, Boolean, and Score checks concurrently.
            </p>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <FileCheck2 className="h-6 w-6 text-brand-600" />
            <h2 className="mt-4 font-semibold text-slate-900">Page-Verified Citations</h2>
            <p className="mt-2 text-sm text-slate-600">
              Every answer cites verified document names and exact page numbers—and declines to
              guess when evidence is missing.
            </p>
          </div>
        </div>
      </section>
    </main>
  );
}
