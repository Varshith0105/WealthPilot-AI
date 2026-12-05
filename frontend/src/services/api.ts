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

const BASE = import.meta.env.VITE_API_URL || "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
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
  return res.json() as Promise<T>;
}

export const api = {
  getHealth: () => request<{ status: string; clients_count: number }>("/health"),
  getDashboardSummary: () => request<DashboardSummary>("/dashboard/summary"),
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
    return request<PaginatedClients>(`/clients?${qs.toString()}`);
  },
  getClientDetail: (id: string) => request<ClientDetail>(`/clients/${id}`),
  getPortfolios: () => request<PortfolioDetail[]>("/portfolios"),
  getPortfolio: (id: string) => request<PortfolioDetail>(`/portfolios/${id}`),
  getAgentsStatus: () => request<any[]>("/agents/status"),
  runAgentWorkflow: (body: {
    client_id: string;
    scenario: string;
    execute_trades: boolean;
  }) =>
    request<any>("/agents/run", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  getMarketOverview: (scenario = "normal") =>
    request<any>(`/market/overview?scenario=${encodeURIComponent(scenario)}`),
  getRiskOverview: () => request<any>("/risk/overview"),
  getComplianceSummary: () => request<any>("/compliance/summary"),
  validateTrade: (body: {
    client_id: string;
    ticker: string;
    side: "BUY" | "SELL";
    quantity: number;
    execute_if_approved: boolean;
  }) =>
    request<TradeValidationResponse>("/compliance/validate", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  getAuditLogs: (limit = 100) => request<any[]>(`/compliance/audit-logs?limit=${limit}`),
  getTransactions: (params?: { client_id?: string; status?: string }) => {
    const qs = new URLSearchParams();
    if (params?.client_id) qs.set("client_id", params.client_id);
    if (params?.status && params.status !== "ALL") qs.set("status", params.status);
    return request<TradeRecord[]>(`/transactions?${qs.toString()}`);
  },
  runSimulation: (body: {
    scenario: string;
    seed: number;
    months: number;
    num_clients: number;
  }) =>
    request<SimulationRecord>("/simulation/run", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  getSimulations: () => request<SimulationRecord[]>("/simulations"),
  getSimulationResults: (simId: string) =>
    request<SimulationMonth[]>(`/simulation/${simId}/results`),
  getPerformanceReport: () => request<any>("/reports/performance"),
  getComplianceReport: () => request<any>("/reports/compliance"),
  getProfile: () => request<UserProfile>("/profile"),
  updateProfile: (body: { display_name: string; role_title?: string }) =>
    request<UserProfile>("/profile", {
      method: "PUT",
      body: JSON.stringify(body),
    }),
};
