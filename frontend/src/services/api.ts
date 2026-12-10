import type {
  ClientDetail,
  DashboardSummary,
  PaginatedClients,
  PortfolioDetail,
  SimulationMonth,
  SimulationRecord,
  TradeRecord,
  TradeValidationResponse,
  UserProfile,
} from "../types/api";

const RAW_API_URL = (import.meta.env.VITE_API_URL ?? "").trim().replace(/\/+$/, "");
const BASE = RAW_API_URL
  ? RAW_API_URL.endsWith("/api")
    ? RAW_API_URL
    : `${RAW_API_URL}/api`
  : "/api";

const CACHE_TTL_MS = 30_000;
const LS_PREFIX = "wp_cache_v1:";
const responseCache = new Map<string, { data: unknown; ts: number }>();
const inflightRequests = new Map<string, Promise<unknown>>();

function readLocalCache<T>(key: string): T | null {
  try {
    const raw = localStorage.getItem(`${LS_PREFIX}${key}`);
    if (!raw) return null;
    const parsed = JSON.parse(raw);
    return (parsed?.data as T) ?? null;
  } catch {
    return null;
  }
}

function writeLocalCache(key: string, data: unknown): void {
  try {
    localStorage.setItem(`${LS_PREFIX}${key}`, JSON.stringify({ data, ts: Date.now() }));
  } catch {
    // Ignore storage quota errors
  }
}

export function invalidateApiCache(prefixes?: string[]): void {
  if (!prefixes || prefixes.length === 0) {
    responseCache.clear();
    try {
      for (let i = localStorage.length - 1; i >= 0; i--) {
        const k = localStorage.key(i);
        if (k && k.startsWith(LS_PREFIX)) localStorage.removeItem(k);
      }
    } catch {
      // Ignore
    }
    return;
  }
  for (const key of responseCache.keys()) {
    if (prefixes.some((p) => key.startsWith(p))) {
      responseCache.delete(key);
    }
  }
  try {
    for (let i = localStorage.length - 1; i >= 0; i--) {
      const k = localStorage.key(i);
      if (k && k.startsWith(LS_PREFIX)) {
        const path = k.slice(LS_PREFIX.length);
        if (prefixes.some((p) => path.startsWith(p))) localStorage.removeItem(k);
      }
    }
  } catch {
    // Ignore
  }
}

async function request<T>(path: string, init?: RequestInit, ttlMs = 0): Promise<T> {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const method = (init?.method ?? "GET").toUpperCase();
  const isCacheableGet = method === "GET" && ttlMs > 0;

  if (isCacheableGet) {
    const cached = responseCache.get(normalizedPath);
    if (cached && Date.now() - cached.ts < ttlMs) {
      return cached.data as T;
    }
    const inflight = inflightRequests.get(normalizedPath);
    if (inflight) {
      return inflight as Promise<T>;
    }
  }

  const url = `${BASE}${normalizedPath}`;
  const exec = async (): Promise<T> => {
    let res: Response;
    try {
      res = await fetch(url, {
        headers: { "Content-Type": "application/json" },
        ...init,
      });
    } catch (err: any) {
      throw new Error(
        `Network/CORS error calling ${url}: ${err?.message || "Failed to fetch"}`
      );
    }
    if (!res.ok) {
      const text = await res.text();
      let msg = text;
      try {
        const parsed = JSON.parse(text);
        if (Array.isArray(parsed?.detail)) {
          msg = parsed.detail
            .map((d: any) => `${d.loc?.slice(1).join(".") || "field"}: ${d.msg}`)
            .join("; ");
        } else if (typeof parsed?.detail === "string") {
          msg = parsed.detail;
        }
      } catch {
        // Keep raw text if not JSON
      }
      throw new Error(`API ${res.status}: ${msg}`);
    }
    const data = (await res.json()) as T;
    if (isCacheableGet) {
      responseCache.set(normalizedPath, { data, ts: Date.now() });
      writeLocalCache(normalizedPath, data);
    }
    return data;
  };

  if (isCacheableGet) {
    const p = exec().finally(() => inflightRequests.delete(normalizedPath));
    inflightRequests.set(normalizedPath, p);
    return p;
  }

  return exec();
}

export const api = {
  getCached: <T,>(path: string): T | null => {
    const normalized = path.startsWith("/") ? path : `/${path}`;
    const mem = responseCache.get(normalized);
    if (mem) return mem.data as T;
    return readLocalCache<T>(normalized);
  },
  getHealth: () => request<{ status: string; clients_count: number }>("/health"),
  getDashboardSummary: () =>
    request<DashboardSummary>("/dashboard/summary", undefined, CACHE_TTL_MS),
  getClients: (params: {
    page?: number;
    page_size?: number;
    search?: string;
    risk_profile?: string;
    min_value?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params.page) qs.set("page", String(params.page));
    if (params.page_size) qs.set("page_size", String(params.page_size));
    if (params.search) qs.set("search", params.search);
    if (params.risk_profile && params.risk_profile !== "all")
      qs.set("risk_profile", params.risk_profile);
    if (params.min_value !== undefined) qs.set("min_value", String(params.min_value));
    return request<PaginatedClients>(`/clients?${qs.toString()}`, undefined, CACHE_TTL_MS);
  },
  getClientDetail: (id: string) =>
    request<ClientDetail>(`/clients/${id}`, undefined, CACHE_TTL_MS),
  getPortfolios: () => request<PortfolioDetail[]>("/portfolios", undefined, CACHE_TTL_MS),
  getPortfolio: (id: string) =>
    request<PortfolioDetail>(`/portfolios/${id}`, undefined, CACHE_TTL_MS),
  getAgentsStatus: () => request<any[]>("/agents/status", undefined, 10_000),
  runAgentWorkflow: async (body: {
    client_id: string;
    scenario: string;
    execute_trades: boolean;
  }) => {
    const res = await request<any>("/agents/run", {
      method: "POST",
      body: JSON.stringify(body),
    });
    invalidateApiCache(["/agents", "/dashboard", "/portfolios", "/clients", "/transactions", "/compliance"]);
    return res;
  },
  getMarketOverview: (scenario = "normal") =>
    request<any>(`/market/overview?scenario=${encodeURIComponent(scenario)}`, undefined, 60_000),
  getRiskOverview: () => request<any>("/risk/overview", undefined, CACHE_TTL_MS),
  getComplianceSummary: () => request<any>("/compliance/summary", undefined, 10_000),
  validateTrade: async (body: {
    client_id: string;
    ticker: string;
    side: "BUY" | "SELL";
    quantity: number;
    execute_if_approved: boolean;
  }) => {
    const res = await request<TradeValidationResponse>("/compliance/validate", {
      method: "POST",
      body: JSON.stringify(body),
    });
    invalidateApiCache(["/compliance", "/dashboard", "/portfolios", "/clients", "/transactions", "/reports"]);
    return res;
  },
  getAuditLogs: (limit = 100) =>
    request<any[]>(`/compliance/audit-logs?limit=${limit}`, undefined, 10_000),
  getTransactions: (params?: { client_id?: string; status?: string }) => {
    const qs = new URLSearchParams();
    if (params?.client_id) qs.set("client_id", params.client_id);
    if (params?.status && params.status !== "ALL") qs.set("status", params.status);
    return request<TradeRecord[]>(`/transactions?${qs.toString()}`, undefined, 10_000);
  },
  runSimulation: async (body: {
    scenario: string;
    seed: number;
    months: number;
    num_clients: number;
  }) => {
    const res = await request<SimulationRecord>("/simulation/run", {
      method: "POST",
      body: JSON.stringify(body),
    });
    invalidateApiCache();
    return res;
  },
  getSimulations: () => request<SimulationRecord[]>("/simulations", undefined, 15_000),
  getSimulationResults: (simId: string) =>
    request<SimulationMonth[]>(`/simulation/${simId}/results`, undefined, 60_000),
  getPerformanceReport: () => request<any>("/reports/performance", undefined, CACHE_TTL_MS),
  getComplianceReport: () => request<any>("/reports/compliance", undefined, CACHE_TTL_MS),
  getProfile: () => request<UserProfile>("/profile", undefined, 60_000),
  updateProfile: async (body: { display_name: string; role_title?: string }) => {
    const res = await request<UserProfile>("/profile", {
      method: "PUT",
      body: JSON.stringify(body),
    });
    invalidateApiCache(["/profile"]);
    return res;
  },
};
