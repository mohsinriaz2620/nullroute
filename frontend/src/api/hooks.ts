import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch, setCsrfToken } from "./client";
import type {
  AuthStatusResponse,
  AuthUserResponse,
  BlocklistItem,
  CategoryItem,
  ClientProfileItem,
  DeviceItem,
  DevicePolicy,
  DiagnosticsQueryResponse,
  LogsPageResponse,
  PauseStatusResponse,
  RuleItem,
  SettingsResponse,
  StatsSummaryResponse,
  SyncListsResponse,
  TestRuleResponse,
  ThreatItem,
  TimeseriesPoint,
  TopItem,
} from "./schema";

export function useAuthStatus() {
  return useQuery({
    queryKey: ["auth", "me"],
    queryFn: async () => {
      const data = await apiFetch<AuthStatusResponse>("/api/me");
      if (data.csrf_token) setCsrfToken(data.csrf_token);
      return data;
    },
    retry: false,
  });
}

export function useLogin() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: { username: string; password: string }) =>
      apiFetch<AuthUserResponse>("/api/login", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: (data) => {
      setCsrfToken(data.csrf_token);
      qc.invalidateQueries({ queryKey: ["auth", "me"] });
    },
  });
}

export function useSetup() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: { username: string; password: string }) =>
      apiFetch<AuthUserResponse>("/api/setup", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: (data) => {
      setCsrfToken(data.csrf_token);
      qc.invalidateQueries({ queryKey: ["auth", "me"] });
    },
  });
}

export function useLogout() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => apiFetch<{ ok: boolean }>("/api/logout", { method: "POST" }),
    onSuccess: () => {
      setCsrfToken(null);
      qc.clear();
    },
  });
}

export function useSummary() {
  return useQuery({
    queryKey: ["stats", "summary"],
    queryFn: () => apiFetch<StatsSummaryResponse>("/api/stats/summary"),
    refetchInterval: 5000,
  });
}

export function useTimeseries(range: "1h" | "6h" | "24h" = "24h") {
  return useQuery({
    queryKey: ["stats", "timeseries", range],
    queryFn: () => apiFetch<TimeseriesPoint[]>(`/api/stats/timeseries?range=${range}`),
    refetchInterval: 15000,
  });
}

export function useTopList(kind: "blocked" | "domains" | "clients", limit = 10) {
  return useQuery({
    queryKey: ["stats", "top", kind, limit],
    queryFn: () => apiFetch<TopItem[]>(`/api/stats/top?kind=${kind}&limit=${limit}`),
    refetchInterval: 10000,
  });
}

export function useLogs(params: { page: number; q?: string; action?: string; client?: string }) {
  const sp = new URLSearchParams({ page: String(params.page), page_size: "50" });
  if (params.q) sp.set("q", params.q);
  if (params.action) sp.set("action", params.action);
  if (params.client) sp.set("client", params.client);
  return useQuery({
    queryKey: ["logs", params],
    queryFn: () => apiFetch<LogsPageResponse>(`/api/logs?${sp.toString()}`),
  });
}

export function useRules(kind?: "allow" | "deny" | "regex") {
  const qs = kind ? `?kind=${kind}` : "";
  return useQuery({
    queryKey: ["rules", kind ?? "all"],
    queryFn: () => apiFetch<RuleItem[]>(`/api/rules${qs}`),
  });
}

export function useCreateRule() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: {
      kind: "allow" | "deny" | "regex";
      match_type: "exact" | "suffix" | "regex";
      value: string;
      comment?: string;
    }) => apiFetch<RuleItem>("/api/rules", { method: "POST", body: JSON.stringify(payload) }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["rules"] }),
  });
}

export function useDeleteRule() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => apiFetch<{ ok: boolean }>(`/api/rules/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["rules"] }),
  });
}

export function useTestRule() {
  return useMutation({
    mutationFn: (domain: string) =>
      apiFetch<TestRuleResponse>("/api/rules/test", {
        method: "POST",
        body: JSON.stringify({ domain }),
      }),
  });
}

export function useLists() {
  return useQuery({
    queryKey: ["lists"],
    queryFn: () => apiFetch<BlocklistItem[]>("/api/lists"),
  });
}

export function useCreateList() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: { name: string; url: string; fmt: "hosts" | "adblock" }) =>
      apiFetch<BlocklistItem>("/api/lists", { method: "POST", body: JSON.stringify(payload) }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["lists"] }),
  });
}

export function useToggleList() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, enabled }: { id: number; enabled: boolean }) =>
      apiFetch<{ ok: boolean }>(`/api/lists/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ enabled }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["lists"] }),
  });
}

export function useDeleteList() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => apiFetch<{ ok: boolean }>(`/api/lists/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["lists"] }),
  });
}

export function useSyncLists() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => apiFetch<SyncListsResponse>("/api/lists/sync", { method: "POST" }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["lists"] });
      qc.invalidateQueries({ queryKey: ["stats", "summary"] });
    },
  });
}

export function useClients() {
  return useQuery({
    queryKey: ["clients"],
    queryFn: () => apiFetch<ClientProfileItem[]>("/api/clients"),
  });
}

export function useCreateClient() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: {
      name: string;
      network: string;
      blocking_mode?: string | null;
      extra_lists?: number[];
      policy?: DevicePolicy;
    }) =>
      apiFetch<ClientProfileItem>("/api/clients", { method: "POST", body: JSON.stringify(payload) }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["clients"] }),
  });
}

export function useUpdateClient() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...body }: { id: number; [key: string]: unknown }) =>
      apiFetch<{ ok: boolean }>(`/api/clients/${id}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["clients"] }),
  });
}

export function useDeleteClient() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: number) =>
      apiFetch<{ ok: boolean }>(`/api/clients/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["clients"] }),
  });
}

export function useDevices() {
  return useQuery({
    queryKey: ["devices"],
    queryFn: () => apiFetch<DeviceItem[]>("/api/devices"),
    refetchInterval: 5000,
  });
}

export function useCategories() {
  return useQuery({
    queryKey: ["categories"],
    queryFn: () => apiFetch<CategoryItem[]>("/api/categories"),
  });
}

export function useSetCategories() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (enabled: string[]) =>
      apiFetch<{ ok: boolean }>("/api/categories", {
        method: "PUT",
        body: JSON.stringify({ enabled }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["categories"] }),
  });
}

export function useThreats() {
  return useQuery({
    queryKey: ["threats"],
    queryFn: () => apiFetch<ThreatItem[]>("/api/threats"),
    refetchInterval: 5000,
  });
}

export function useClearThreats() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => apiFetch<{ ok: boolean }>("/api/threats", { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["threats"] }),
  });
}

export function useSettings() {
  return useQuery({
    queryKey: ["settings"],
    queryFn: () => apiFetch<SettingsResponse>("/api/settings"),
  });
}

export function useUpdateSettings() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: Partial<SettingsResponse>) =>
      apiFetch<SettingsResponse>("/api/settings", {
        method: "PUT",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["settings"] }),
  });
}

export function useChangePassword() {
  return useMutation({
    mutationFn: (payload: { current_password: string; new_password: string }) =>
      apiFetch<{ ok: boolean }>("/api/password", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
  });
}

export function usePause() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (minutes: number) =>
      apiFetch<PauseStatusResponse>("/api/pause", {
        method: "POST",
        body: JSON.stringify({ minutes }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["stats", "summary"] }),
  });
}

export function useResume() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => apiFetch<PauseStatusResponse>("/api/pause", { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["stats", "summary"] }),
  });
}

export function useDiagnosticsQuery() {
  return useMutation({
    mutationFn: (payload: { name: string; type: string; skip_cache?: boolean }) =>
      apiFetch<DiagnosticsQueryResponse>("/api/diagnostics/query", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
  });
}
