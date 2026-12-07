"use client";

import { motion } from "framer-motion";
import {
  Bot,
  BrainCircuit,
  Building2,
  ExternalLink,
  FileText,
  LayoutDashboard,
  Loader2,
  LogOut,
  ShieldCheck,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { ReactNode, useEffect } from "react";

import { useAuth } from "@/lib/auth/use-auth";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { href: "/dashboard/knowledge-base", label: "Knowledge Base", icon: FileText },
  { href: "/dashboard/assistant", label: "Assistant & Embed", icon: Bot },
];

export function DashboardShell({ children }: { children: ReactNode }) {
  const { session, isLoading, isError, hasToken, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();

  useEffect(() => {
    if (!hasToken || (!isLoading && (isError || !session))) {
      router.replace("/login");
    }
  }, [hasToken, isLoading, isError, session, router]);

  if (!hasToken || isLoading || !session) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 text-slate-700">
        <div className="flex items-center gap-2.5 rounded-2xl border border-slate-200 bg-white px-5 py-3.5 text-sm font-medium shadow-sm">
          <Loader2 className="h-4 w-4 animate-spin text-brand-600" aria-hidden="true" />
          <span>Verifying organization session...</span>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <a
        href="#dashboard-main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-white focus:px-4 focus:py-2 focus:text-sm focus:font-semibold focus:shadow-lg"
      >
        Skip to content
      </a>

      <div className="flex min-h-screen flex-col lg:flex-row">
        {/* Sidebar Rail */}
        <aside className="flex flex-col border-b border-slate-800 bg-slate-950 text-slate-100 lg:sticky lg:top-0 lg:h-screen lg:w-72 lg:shrink-0 lg:border-b-0 lg:border-r">
          <div className="flex items-center justify-between border-b border-slate-800/80 px-5 py-4">
            <Link href="/dashboard" className="flex items-center gap-2.5 font-semibold tracking-tight">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600 text-white shadow-sm">
                <BrainCircuit className="h-4.5 w-4.5" aria-hidden="true" />
              </div>
              <span className="text-base text-white">DecisionKB</span>
            </Link>
            <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[11px] font-medium text-emerald-300">
              <ShieldCheck className="h-3 w-3" aria-hidden="true" />
              Isolated
            </span>
          </div>

          {/* Tenant Identity Card */}
          <div className="mx-3 mt-4 rounded-xl border border-slate-800 bg-slate-900/70 p-3.5">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-800 text-brand-400">
                <Building2 className="h-4 w-4" aria-hidden="true" />
              </div>
              <div className="min-w-0">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                  Workspace
                </p>
                <p className="truncate text-sm font-semibold text-white">
                  {session.organization.name}
                </p>
              </div>
            </div>
            <p className="mt-2 truncate border-t border-slate-800 pt-2 text-xs text-slate-400">
              {session.user.full_name} · {session.user.email}
            </p>
          </div>

          <nav
            aria-label="Dashboard navigation"
            className="flex gap-1.5 overflow-x-auto px-3 py-4 lg:flex-1 lg:flex-col"
          >
            {NAV_ITEMS.map((item) => {
              const active = pathname === item.href;
              const Icon = item.icon;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  className={`relative flex shrink-0 items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition ${
                    active ? "text-white" : "text-slate-300 hover:bg-slate-900 hover:text-white"
                  }`}
                >
                  {active && (
                    <motion.span
                      layoutId="dashboard-nav-pill"
                      transition={{ type: "spring", stiffness: 380, damping: 32 }}
                      className="absolute inset-0 rounded-xl bg-brand-600 shadow-sm"
                    />
                  )}
                  <Icon className="relative z-10 h-4 w-4" aria-hidden="true" />
                  <span className="relative z-10">{item.label}</span>
                </Link>
              );
            })}

            <Link
              href="/demo/external-embed"
              className="flex shrink-0 items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium text-slate-300 transition hover:bg-slate-900 hover:text-white"
            >
              <ExternalLink className="h-4 w-4" aria-hidden="true" />
              <span>Iframe Demo</span>
            </Link>
          </nav>

          <div className="border-t border-slate-800/80 p-3">
            <button
              type="button"
              onClick={() => void logout()}
              className="flex w-full items-center gap-2.5 rounded-xl px-3.5 py-2.5 text-sm font-medium text-slate-300 transition hover:bg-rose-500/10 hover:text-rose-300 focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-500"
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
              <span>Sign out</span>
            </button>
          </div>
        </aside>

        {/* Main Workspace Surface */}
        <main id="dashboard-main" className="min-w-0 flex-1 px-4 py-6 sm:px-8 sm:py-8 lg:px-10">
          <div className="mx-auto max-w-6xl">{children}</div>
        </main>
      </div>
    </div>
  );
}
