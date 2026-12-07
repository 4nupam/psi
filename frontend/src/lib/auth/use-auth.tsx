"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useCallback } from "react";

import { apiClient, getStoredToken, setStoredToken } from "@/lib/api/client";
import type { AuthResponse, MeResponse } from "@/types/api";

export function useAuth() {
  const queryClient = useQueryClient();
  const router = useRouter();

  const meQuery = useQuery<MeResponse>({
    queryKey: ["auth", "me"],
    queryFn: () => apiClient.me(),
    enabled: typeof window !== "undefined" && Boolean(getStoredToken()),
    retry: false,
  });

  const handleAuthSuccess = useCallback(
    (auth: AuthResponse) => {
      setStoredToken(auth.access_token);
      queryClient.setQueryData<MeResponse>(["auth", "me"], {
        user: auth.user,
        organization: auth.organization,
      });
      router.push("/dashboard");
    },
    [queryClient, router]
  );

  const logout = useCallback(async () => {
    try {
      await apiClient.logout();
    } finally {
      setStoredToken(null);
      queryClient.clear();
      router.push("/login");
    }
  }, [queryClient, router]);

  return {
    session: meQuery.data ?? null,
    isLoading: meQuery.isLoading,
    isError: meQuery.isError,
    hasToken: typeof window !== "undefined" && Boolean(getStoredToken()),
    handleAuthSuccess,
    logout,
  };
}
