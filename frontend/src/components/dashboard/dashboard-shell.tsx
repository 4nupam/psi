"use client";

import {
  Bot,
  BrainCircuit,
  ExternalLink,
  FileText,
  LayoutDashboard,
  Loader2,
  LogOut,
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
      <div className="flex min-h-screen items-center justify-center bg-slate-50 text-slate-600">
        <div className="flex items-center gap-2 text-sm font-medium">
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

      <div className="mx-auto flex max-w-7xl flex-col lg:flex-row">
        <aside className="border-b border-slate-200 bg-white lg:min-h-screen lg:w-64 lg:border-b-0 lg:border-r">
          <div className="flex items-center justify-between px-5 py-4 lg:border-b lg:border-slate-100">
            <Link href="/dashboard" className="flex items-center gap-2 font-semibold">
              <BrainCircuit className="h-6 w-6 text-brand-600" aria-hidden="true" />
              <span>DecisionKB</span>
            </Link>
          </div>

          <div className="border-b border-slate-100 px-5 py-3">
            <p className="text-xs font-medium uppercase tracking-wider text-slate-400">
              Organization
            </p>
            <p className="mt-0.5 truncate text-sm font-semibold text-slate-900">
              {session.organization.name}
            </p>
            <p className="truncate text-xs text-slate-500">{session.user.email}</p>
          </div>

          <nav aria-label="Dashboard navigation" className="flex gap-1 overflow-x-auto p-3 lg:flex-col">
            {NAV_ITEMS.map((item) => {
              const active = pathname === item.href;
              const Icon = item.icon;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  className={`flex shrink-0 items-center gap-2.5 rounded-xl px-3.5 py-2.5 text-sm font-medium transition ${
                    active
                      ? "bg-brand-50 text-brand-700"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                  }`}
                >
                  <Icon className="h-4 w-4" aria-hidden="true" />
                  <span>{item.label}</span>
                </Link>
              );
            })}
            <Link
              href="/demo/external-embed"
              className="flex shrink-0 items-center gap-2.5 rounded-xl px-3.5 py-2.5 text-sm font-medium text-slate-600 transition hover:bg-slate-100 hover:text-slate-900"
            >
              <ExternalLink className="h-4 w-4" aria-hidden="true" />
              <span>Iframe Demo</span>
            </Link>
          </nav>

          <div className="border-t border-slate-100 p-3 lg:mt-auto">
            <button
              type="button"
              onClick={() => void logout()}
              className="flex w-full items-center gap-2.5 rounded-xl px-3.5 py-2.5 text-sm font-medium text-slate-600 transition hover:bg-rose-50 hover:text-rose-700"
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
              <span>Sign out</span>
            </button>
          </div>
        </aside>

        <main id="dashboard-main" className="flex-1 px-4 py-6 sm:px-8 sm:py-8">
          {children}
        </main>
      </div>
    </div>
  );
}
