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

const registerSchema = z.object({
  organization_name: z
    .string()
    .trim()
    .min(2, "Organization name must be at least 2 characters.")
    .max(160),
  full_name: z
    .string()
    .trim()
    .min(2, "Full name must be at least 2 characters.")
    .max(160),
  email: z.string().trim().email("Enter a valid work email address."),
  password: z
    .string()
    .min(8, "Password must be at least 8 characters.")
    .max(128),
});

type RegisterValues = z.infer<typeof registerSchema>;

export default function RegisterPage() {
  const { handleAuthSuccess } = useAuth();
  const [serverError, setServerError] = useState<string | null>(null);
  const [showPassword, setShowPassword] = useState(false);

  const orgId = useId();
  const nameId = useId();
  const emailId = useId();
  const pwdId = useId();
  const pwdHintId = useId();

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<RegisterValues>({
    resolver: zodResolver(registerSchema),
    mode: "onBlur",
  });

  const onSubmit = async (values: RegisterValues) => {
    setServerError(null);
    try {
      const auth = await apiClient.register(values);
      handleAuthSuccess(auth);
    } catch (err) {
      setServerError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to complete registration. Please try again."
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
          Create your organization
        </h1>
        <p className="mt-1.5 text-sm text-slate-600">
          Provision an isolated knowledge base and embeddable AI decision assistant.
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
            <label htmlFor={orgId} className="block text-sm font-medium text-slate-800">
              Organization name
            </label>
            <input
              id={orgId}
              type="text"
              autoComplete="organization"
              aria-invalid={Boolean(errors.organization_name)}
              aria-describedby={errors.organization_name ? `${orgId}-err` : undefined}
              {...register("organization_name")}
              className="mt-1.5 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-base text-slate-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-600"
              placeholder="Apex University"
            />
            {errors.organization_name && (
              <p id={`${orgId}-err`} className="mt-1 text-xs text-rose-600">
                {errors.organization_name.message}
              </p>
            )}
          </div>

          <div>
            <label htmlFor={nameId} className="block text-sm font-medium text-slate-800">
              Admin full name
            </label>
            <input
              id={nameId}
              type="text"
              autoComplete="name"
              aria-invalid={Boolean(errors.full_name)}
              aria-describedby={errors.full_name ? `${nameId}-err` : undefined}
              {...register("full_name")}
              className="mt-1.5 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-base text-slate-900 focus-visible:outline focus-visible:outline-2 focus-visible:outline-brand-600"
              placeholder="Jane Doe"
            />
            {errors.full_name && (
              <p id={`${nameId}-err`} className="mt-1 text-xs text-rose-600">
                {errors.full_name.message}
              </p>
            )}
          </div>

          <div>
            <label htmlFor={emailId} className="block text-sm font-medium text-slate-800">
              Work email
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
            <div className="flex items-center justify-between">
              <label htmlFor={pwdId} className="block text-sm font-medium text-slate-800">
                Password
              </label>
              <span id={pwdHintId} className="text-xs text-slate-500">
                8+ characters
              </span>
            </div>
            <div className="relative mt-1.5">
              <input
                id={pwdId}
                type={showPassword ? "text" : "password"}
                autoComplete="new-password"
                aria-invalid={Boolean(errors.password)}
                aria-describedby={`${pwdHintId} ${errors.password ? `${pwdId}-err` : ""}`.trim()}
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
            <span>{isSubmitting ? "Creating organization..." : "Create organization"}</span>
          </button>
        </form>

        <p className="mt-6 text-center text-sm text-slate-600">
          Already registered?{" "}
          <Link href="/login" className="font-semibold text-brand-600 hover:underline">
            Sign in
          </Link>
        </p>
      </motion.div>
    </main>
  );
}
