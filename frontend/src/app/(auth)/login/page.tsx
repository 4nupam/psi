"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { motion } from "framer-motion";
import { BrainCircuit, Eye, EyeOff, Loader2 } from "lucide-react";
import Link from "next/link";
import { useId, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { ApiClientError, apiClient } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/use-auth";

const loginSchema = z.object({
  email: z.string().trim().email("Enter a valid email address."),
  password: z.string().min(1, "Password is required."),
});

type LoginValues = z.infer<typeof loginSchema>;

export default function LoginPage() {
  const { handleAuthSuccess } = useAuth();
  const [serverError, setServerError] = useState<string | null>(null);
  const [showPassword, setShowPassword] = useState(false);

  const emailId = useId();
  const pwdId = useId();

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
    mode: "onBlur",
  });

  const onSubmit = async (values: LoginValues) => {
    setServerError(null);
    try {
      const auth = await apiClient.login(values);
      handleAuthSuccess(auth);
    } catch (err) {
      setServerError(
        err instanceof ApiClientError
          ? err.message
          : "Invalid credentials or server unreachable."
      );
    }
  };

  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-12">
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.25 }}
        className="w-full max-w-md rounded-2xl border border-slate-200 bg-white p-8 shadow-sm"
      >
        <div className="flex items-center gap-2 text-brand-600">
          <BrainCircuit className="h-6 w-6" aria-hidden="true" />
          <span className="font-semibold tracking-tight text-slate-900">DecisionKB</span>
        </div>
        <h1 className="mt-5 text-2xl font-bold tracking-tight text-slate-900">
          Sign in to your organization
        </h1>
        <p className="mt-1.5 text-sm text-slate-600">
          Manage your PDF knowledge base, assistant URL, and embed settings.
        </p>

        {serverError && (
          <div
            role="alert"
            className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800"
          >
            {serverError}
          </div>
        )}

        <form onSubmit={handleSubmit(onSubmit)} noValidate className="mt-6 space-y-4">
          <div>
            <label htmlFor={emailId} className="block text-sm font-medium text-slate-800">
              Email
            </label>
            <input
              id={emailId}
              type="email"
              autoComplete="email"
              autoCapitalize="none"
              spellCheck={false}
              aria-invalid={Boolean(errors.email)}
              aria-describedby={errors.email ? `${emailId}-err` : undefined}
              {...register("email")}
              className="mt-1.5 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-base text-slate-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-600"
              placeholder="admin@apex.edu"
            />
            {errors.email && (
              <p id={`${emailId}-err`} className="mt-1 text-xs text-rose-600">
                {errors.email.message}
              </p>
            )}
          </div>

          <div>
            <label htmlFor={pwdId} className="block text-sm font-medium text-slate-800">
              Password
            </label>
            <div className="relative mt-1.5">
              <input
                id={pwdId}
                type={showPassword ? "text" : "password"}
                autoComplete="current-password"
                aria-invalid={Boolean(errors.password)}
                aria-describedby={errors.password ? `${pwdId}-err` : undefined}
                {...register("password")}
                className="w-full rounded-xl border border-slate-300 py-2.5 pl-3.5 pr-11 text-base text-slate-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-600"
              />
              <button
                type="button"
                aria-pressed={showPassword}
                aria-label={showPassword ? "Hide password" : "Show password"}
                onClick={() => setShowPassword((prev) => !prev)}
                className="absolute right-2 top-1/2 -translate-y-1/2 rounded-lg p-1.5 text-slate-500 hover:bg-slate-100"
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
            {errors.password && (
              <p id={`${pwdId}-err`} className="mt-1 text-xs text-rose-600">
                {errors.password.message}
              </p>
            )}
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="mt-2 inline-flex w-full items-center justify-center gap-2 rounded-xl bg-brand-600 px-4 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-brand-700 disabled:opacity-60 focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-600"
          >
            {isSubmitting && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
            <span>{isSubmitting ? "Signing in..." : "Sign in"}</span>
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-slate-600">
          Need a new organization workspace?{" "}
          <Link href="/register" className="font-semibold text-brand-600 hover:underline">
            Register
          </Link>
        </p>
      </motion.div>
    </main>
  );
}
