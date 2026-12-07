"use client";

import { ArrowLeft, Globe, Sparkles } from "lucide-react";
import Link from "next/link";
import { Suspense, useEffect, useId, useState } from "react";
import { useSearchParams } from "next/navigation";

import { APP_BASE_URL } from "@/lib/env";

function ExternalEmbedDemoInner() {
  const searchParams = useSearchParams();
  const initialUrl = searchParams.get("embedUrl") ?? "";
  const [embedUrl, setEmbedUrl] = useState(initialUrl);
  const [tokenInput, setTokenInput] = useState("");
  const inputId = useId();

  useEffect(() => {
    if (initialUrl) setEmbedUrl(initialUrl);
  }, [initialUrl]);

  const resolvedSrc = embedUrl.trim()
    ? embedUrl.trim()
    : tokenInput.trim()
      ? `${APP_BASE_URL}/embed/${encodeURIComponent(tokenInput.trim())}`
      : "";

  return (
    <main className="min-h-screen bg-gradient-to-b from-slate-100 to-slate-200 px-4 py-8 text-slate-900 sm:px-8">
      <div className="mx-auto max-w-6xl space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <Link
            href="/dashboard/assistant"
            className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-700 hover:text-slate-900"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to Assistant Settings</span>
          </Link>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-white px-3 py-1 text-xs font-medium text-slate-700 shadow-sm">
            <Globe className="h-3.5 w-3.5 text-brand-600" aria-hidden="true" />
            Simulated Third-Party Website
          </span>
        </div>

        <div className="grid gap-8 rounded-3xl border border-slate-200 bg-white p-6 shadow-sm lg:grid-cols-12 lg:p-8">
          <div className="space-y-4 lg:col-span-6">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-brand-50 px-3 py-1 text-xs font-semibold text-brand-700">
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              Iframe Integration Demo
            </span>
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">
              External Organization Portal
            </h1>
            <p className="text-sm leading-relaxed text-slate-600">
              This page simulates an external customer or university portal embedding the
              organization&apos;s assistant via an <code>&lt;iframe&gt;</code> without requiring
              visitors to log in.
            </p>

            <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
              <label htmlFor={inputId} className="block text-xs font-semibold uppercase tracking-wide text-slate-600">
                Paste Assistant Token or Embed URL
              </label>
              <input
                id={inputId}
                type="text"
                value={embedUrl || tokenInput}
                onChange={(e) => {
                  const val = e.target.value;
                  if (val.startsWith("http://") || val.startsWith("https://")) {
                    setEmbedUrl(val);
                    setTokenInput("");
                  } else {
                    setEmbedUrl("");
                    setTokenInput(val);
                  }
                }}
                placeholder="ast_... or http://localhost:3000/embed/ast_..."
                className="mt-2 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2 font-mono text-xs text-slate-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-600"
              />
            </div>

            <div className="rounded-2xl border border-slate-200 p-4 text-xs text-slate-600">
              <p className="font-semibold text-slate-800">How it works</p>
              <ul className="mt-2 list-disc space-y-1 pl-4">
                <li>No admin JWT or session cookies are shared inside the iframe.</li>
                <li>Every question is validated server-side via the assistant token.</li>
                <li>CSP headers allow embedding on <code>/embed/*</code> while blocking framing of <code>/dashboard/*</code>.</li>
              </ul>
            </div>
          </div>

          <div className="lg:col-span-6">
            {resolvedSrc ? (
              <iframe
                src={resolvedSrc}
                title="Embedded AI Knowledge & Decision Assistant"
                className="h-[620px] w-full rounded-2xl border border-slate-200 bg-white shadow-md"
              />
            ) : (
              <div className="flex h-[620px] flex-col items-center justify-center rounded-2xl border-2 border-dashed border-slate-300 bg-slate-50 p-6 text-center">
                <Globe className="h-8 w-8 text-slate-400" aria-hidden="true" />
                <p className="mt-2 text-sm font-medium text-slate-700">
                  Enter an assistant token or embed URL to preview the live iframe
                </p>
              </div>
            )}
          </div>
        </div>
      </div>
    </main>
  );
}

export default function ExternalEmbedDemoPage() {
  return (
    <Suspense
      fallback={
        <div className="flex min-h-screen items-center justify-center bg-slate-100 text-sm text-slate-600">
          Loading embed demo...
        </div>
      }
    >
      <ExternalEmbedDemoInner />
    </Suspense>
  );
}
