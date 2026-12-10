import React, { useEffect, useMemo, useState } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Wallet,
  TrendingUp,
  Users,
  ShieldCheck,
  Briefcase,
  ChevronLeft,
  ChevronRight,
  ArrowUpDown,
  AlertCircle,
  RefreshCw,
} from "lucide-react";
import { api } from "../services/api";
import type { ClientSummary, DashboardSummary } from "../types/api";
import { KpiCard } from "../components/KpiCard";
import { StatusBadge } from "../components/StatusBadge";
import type { NavKey } from "../layouts/DashboardLayout";
import { useProfile } from "../context/ProfileContext";

interface OverviewPageProps {
  searchQuery: string;
  onNavigate: (page: NavKey) => void;
  onSelectClient: (clientId: string) => void;
  onClearSearch?: () => void;
  onStatsLoaded?: (rejectedTrades: number) => void;
}

const DONUT_COLORS = ["#030403", "#5BD62A", "#46DE67", "#AFC0C2", "#575B53"];

export const OverviewPage: React.FC<OverviewPageProps> = ({
  searchQuery,
  onNavigate,
  onSelectClient,
  onClearSearch,
  onStatsLoaded,
}) => {
  const initialSummary = api.getCached<DashboardSummary>("/dashboard/summary");
  const [summary, setSummary] = useState<DashboardSummary | null>(initialSummary);
  const [clients, setClients] = useState<ClientSummary[]>([]);
  const [totalClients, setTotalClients] = useState(0);
  const [page, setPage] = useState(1);
  const [riskFilter, setRiskFilter] = useState<string>("all");
  const [sortBy, setSortBy] = useState<"id" | "value" | "return">("id");
  const [sortAsc, setSortAsc] = useState(true);
  const [timeframe, setTimeframe] = useState<"1M" | "3M" | "6M" | "1Y" | "2Y">("2Y");
  const [loading, setLoading] = useState(!initialSummary);
  const [slowWake, setSlowWake] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const { profile } = useProfile();

  const loadSummary = (silent = false) => {
    if (!silent) setLoading(true);
    setError(null);
    const timer = window.setTimeout(() => setSlowWake(true), 2500);
    api
      .getDashboardSummary()
      .then((res) => {
        setSummary(res);
        onStatsLoaded?.(res.rejected_trades);
      })
      .catch((err) => {
        if (!summary) {
          setError(err?.message || "Failed to load dashboard data.");
        }
      })
      .finally(() => {
        window.clearTimeout(timer);
        setSlowWake(false);
        setLoading(false);
      });
  };

  useEffect(() => {
    if (initialSummary) {
      onStatsLoaded?.(initialSummary.rejected_trades);
      loadSummary(true);
    } else {
      loadSummary(false);
    }
  }, []);

  useEffect(() => {
    setPage(1);
  }, [searchQuery, riskFilter]);

  useEffect(() => {
    api
      .getClients({
        page,
        page_size: 10,
        search: searchQuery,
        risk_profile: riskFilter,
      })
      .then((res) => {
        setClients(res.items);
        setTotalClients(res.total);
      })
      .catch(console.error);
  }, [page, searchQuery, riskFilter]);

  const sortedClients = useMemo(() => {
    const copy = [...clients];
    copy.sort((a, b) => {
      let diff = 0;
      if (sortBy === "value") diff = a.portfolio_value - b.portfolio_value;
      else if (sortBy === "return") diff = a.unrealized_return_pct - b.unrealized_return_pct;
      else diff = a.id.localeCompare(b.id);
      return sortAsc ? diff : -diff;
    });
    return copy;
  }, [clients, sortBy, sortAsc]);

  const toggleSort = (col: "id" | "value" | "return") => {
    if (sortBy === col) setSortAsc(!sortAsc);
    else {
      setSortBy(col);
      setSortAsc(col === "id");
    }
  };

  const tfSliceMap: Record<string, number> = {
    "1M": 2,
    "3M": 3,
    "6M": 6,
    "1Y": 12,
    "2Y": 24,
  };
  const chartData = useMemo(
    () => (summary ? summary.performance_series.slice(-tfSliceMap[timeframe]) : []),
    [summary, timeframe]
  );

  const donutData = useMemo(
    () =>
      summary
        ? Object.entries(summary.category_allocation).map(([k, v]) => ({
            name: k.replace("_", " ").toUpperCase(),
            value: v,
          }))
        : [],
    [summary]
  );

  if (loading) {
    return (
      <div className="space-y-6 animate-pulse">
        {slowWake && (
          <div className="px-4 py-2.5 rounded-xl bg-white border border-[#E7EAE6] text-xs font-medium text-[#575B53] flex items-center gap-2">
            <span className="h-2 w-2 rounded-full bg-[#5BD62A] animate-ping" />
            Waking up backend server on Render (free-tier cold start can take ~30–50s on first visit)...
          </div>
        )}
        <div className="flex flex-wrap justify-between items-center gap-4 min-h-[56px]">
          <div className="h-12 w-72 bg-white rounded-2xl border border-[#E7EAE6]" />
          <div className="h-10 w-64 bg-white rounded-2xl border border-[#E7EAE6]" />
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-4">
          {[1, 2, 3, 4, 5].map((i) => (
            <div key={i} className="h-[132px] bg-white rounded-2xl border border-[#E7EAE6]" />
          ))}
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="h-[388px] bg-white rounded-2xl border border-[#E7EAE6] lg:col-span-2" />
          <div className="h-[388px] bg-white rounded-2xl border border-[#E7EAE6]" />
        </div>
        <div className="h-[520px] bg-white rounded-2xl border border-[#E7EAE6]" />
      </div>
    );
  }

  if (error || !summary) {
    return (
      <div className="wp-card p-8 flex flex-col items-center justify-center text-center">
        <AlertCircle className="text-red-600 mb-3" size={28} />
        <h3 className="text-base font-bold text-[#030403]">Unable to load dashboard</h3>
        <p className="text-sm text-[#575B53] mt-1 mb-4">{error}</p>
        <button
          onClick={() => loadSummary(false)}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#030403] text-white text-sm font-semibold"
        >
          <RefreshCw size={14} />
          Retry
        </button>
      </div>
    );
  }

  const fmtMoney = (n: number) =>
    new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: "USD",
      maximumFractionDigits: 0,
    }).format(n);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-[#030403]">
            Welcome back, {profile.display_name}
          </h2>
          <p className="text-sm text-[#575B53] mt-0.5">
            Here&apos;s your autonomous portfolio management overview.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <button
            onClick={() => onNavigate("agents")}
            className="px-4 py-2.5 rounded-xl bg-white border border-[#E7EAE6] text-xs sm:text-sm font-semibold text-[#030403] hover:bg-[#F5F6F4] transition"
          >
            Run AI Agents
          </button>
          <button
            onClick={() => onNavigate("simulation")}
            className="px-4 py-2.5 rounded-xl bg-[#030403] text-white text-xs sm:text-sm font-semibold hover:bg-[#1a1c1a] transition shadow-sm"
          >
            Launch 2Y Simulation
          </button>
        </div>
      </div>

      {/* 5 Top KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5 gap-4">
        <KpiCard
          title="Total AUM"
          value={fmtMoney(summary.total_aum)}
          subtitle="50 synthetic mandates"
          icon={<Wallet size={18} />}
        />
        <KpiCard
          title="Portfolio Value"
          value={fmtMoney(summary.total_portfolio_value)}
          subtitle="Mark-to-market NAV"
          trend={`${summary.overall_return_pct >= 0 ? "+" : ""}${summary.overall_return_pct}%`}
          positive={summary.overall_return_pct >= 0}
          icon={<Briefcase size={18} />}
        />
        <KpiCard
          title="Overall Return"
          value={`${summary.overall_return_pct >= 0 ? "+" : ""}${summary.overall_return_pct}%`}
          subtitle="Cumulative return"
          positive={summary.overall_return_pct >= 0}
          icon={<TrendingUp size={18} />}
        />
        <KpiCard
          title="Active Clients"
          value={String(summary.active_clients)}
          subtitle="Isolated ledgers"
          icon={<Users size={18} />}
        />
        <KpiCard
          title="Compliance Breaches"
          value={String(summary.compliance_violations)}
          subtitle={`${summary.rejected_trades} invalid blocked`}
          trend="Zero Breaches"
          positive={true}
          icon={<ShieldCheck size={18} />}
        />
      </div>

      {/* Main Chart + Asset Allocation Donut */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="wp-card p-6 lg:col-span-2">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-6">
            <div>
              <h3 className="text-base font-bold text-[#030403]">
                Portfolio Performance Overview
              </h3>
              <p className="text-xs text-[#575B53] mt-0.5">
                Simulated aggregate AUM trajectory ({summary.synthetic_data_label})
              </p>
            </div>
            <div className="flex items-center gap-1 bg-[#F5F6F4] p-1 rounded-xl border border-[#E7EAE6]">
              {(["1M", "3M", "6M", "1Y", "2Y"] as const).map((tf) => (
                <button
                  key={tf}
                  onClick={() => setTimeframe(tf)}
                  className={`px-3 py-1 rounded-lg text-xs font-semibold transition ${
                    timeframe === tf
                      ? "bg-[#030403] text-white shadow-sm"
                      : "text-[#575B53] hover:text-[#030403]"
                  }`}
                >
                  {tf}
                </button>
              ))}
            </div>
          </div>

          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={chartData}>
                <defs>
                  <linearGradient id="wpGreenGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#5BD62A" stopOpacity={0.28} />
                    <stop offset="95%" stopColor="#5BD62A" stopOpacity={0.0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#E7EAE6" vertical={false} />
                <XAxis
                  dataKey="label"
                  tick={{ fontSize: 11, fill: "#575B53" }}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  tick={{ fontSize: 11, fill: "#575B53" }}
                  tickFormatter={(v) => `$${(v / 1e6).toFixed(1)}M`}
                  axisLine={false}
                  tickLine={false}
                  width={60}
                />
                <Tooltip
                  formatter={(val: number, _name, item: any) => [
                    `${fmtMoney(val)} (${item?.payload?.return_pct >= 0 ? "+" : ""}${item?.payload?.return_pct ?? 0}%)`,
                    "Aggregate AUM",
                  ]}
                  contentStyle={{
                    backgroundColor: "#030403",
                    color: "#FFFFFF",
                    borderRadius: "12px",
                    border: "none",
                    fontSize: "12px",
                    padding: "8px 12px",
                  }}
                  itemStyle={{ color: "#5BD62A", fontWeight: 600 }}
                  labelStyle={{ color: "#AFC0C2", marginBottom: "2px" }}
                />
                <Area
                  type="monotone"
                  dataKey="portfolio_value"
                  stroke="#5BD62A"
                  strokeWidth={2.5}
                  fillOpacity={1}
                  fill="url(#wpGreenGrad)"
                  activeDot={{ r: 5, fill: "#030403", stroke: "#5BD62A", strokeWidth: 2 }}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="wp-card p-6 flex flex-col justify-between">
          <div>
            <h3 className="text-base font-bold text-[#030403]">Asset Allocation</h3>
            <p className="text-xs text-[#575B53] mt-0.5">
              Aggregate exposure across 5 asset classes
            </p>
          </div>
          <div className="relative h-56 my-2">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={donutData}
                  dataKey="value"
                  nameKey="name"
                  innerRadius={58}
                  outerRadius={86}
                  paddingAngle={3}
                  stroke="none"
                >
                  {donutData.map((_entry, idx) => (
                    <Cell
                      key={idx}
                      fill={DONUT_COLORS[idx % DONUT_COLORS.length]}
                    />
                  ))}
                </Pie>
                <Tooltip
                  formatter={(v: number) => `${v}%`}
                  contentStyle={{
                    borderRadius: "10px",
                    borderColor: "#E7EAE6",
                    fontSize: "12px",
                  }}
                />
              </PieChart>
            </ResponsiveContainer>
            <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
              <span className="text-lg font-bold text-[#030403] tabular-nums">100%</span>
              <span className="text-[10px] uppercase tracking-wider text-[#575B53]">
                Allocated
              </span>
            </div>
          </div>
          <div className="space-y-2.5 pt-2 border-t border-[#F5F6F4]">
            {donutData.map((d, idx) => (
              <div key={d.name} className="flex items-center justify-between text-xs">
                <div className="flex items-center gap-2">
                  <span
                    className="h-2.5 w-2.5 rounded-full shrink-0"
                    style={{ backgroundColor: DONUT_COLORS[idx % DONUT_COLORS.length] }}
                  />
                  <span className="text-[#575B53] font-medium">{d.name}</span>
                </div>
                <span className="font-semibold text-[#030403] tabular-nums">
                  {d.value}%
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Client Portfolio Table */}
      <div className="wp-card p-6">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <div>
            <h3 className="text-base font-bold text-[#030403]">
              Client Portfolio Directory ({totalClients})
            </h3>
            <p className="text-xs text-[#575B53] mt-0.5">
              Inspect holdings, constraints, and real-time compliance status
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <div className="flex items-center gap-1 bg-[#F5F6F4] p-1 rounded-xl border border-[#E7EAE6]">
              {["all", "conservative", "moderate", "aggressive"].map((rf) => (
                <button
                  key={rf}
                  onClick={() => setRiskFilter(rf)}
                  className={`px-2.5 py-1 rounded-lg text-xs font-semibold capitalize transition ${
                    riskFilter === rf
                      ? "bg-[#030403] text-white"
                      : "text-[#575B53] hover:text-[#030403]"
                  }`}
                >
                  {rf}
                </button>
              ))}
            </div>

            <div className="flex items-center gap-1.5 text-xs">
              <button
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="p-1.5 rounded-lg border border-[#E7EAE6] disabled:opacity-40 hover:bg-[#F5F6F4]"
                aria-label="Previous page"
              >
                <ChevronLeft size={16} />
              </button>
              <span className="font-medium text-[#575B53] tabular-nums px-1">
                {page} / {Math.max(1, Math.ceil(totalClients / 10))}
              </span>
              <button
                disabled={page * 10 >= totalClients}
                onClick={() => setPage((p) => p + 1)}
                className="p-1.5 rounded-lg border border-[#E7EAE6] disabled:opacity-40 hover:bg-[#F5F6F4]"
                aria-label="Next page"
              >
                <ChevronRight size={16} />
              </button>
            </div>
          </div>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-[#E7EAE6] text-[11px] font-semibold text-[#575B53] uppercase tracking-wider">
                <th className="py-3 px-3">Client</th>
                <th className="py-3 px-3">
                  <button
                    onClick={() => toggleSort("id")}
                    className="inline-flex items-center gap-1 hover:text-[#030403]"
                  >
                    ID <ArrowUpDown size={12} />
                  </button>
                </th>
                <th className="py-3 px-3">Risk Profile</th>
                <th className="py-3 px-3 text-right">
                  <button
                    onClick={() => toggleSort("value")}
                    className="inline-flex items-center gap-1 hover:text-[#030403]"
                  >
                    Portfolio Value <ArrowUpDown size={12} />
                  </button>
                </th>
                <th className="py-3 px-3 text-right">
                  <button
                    onClick={() => toggleSort("return")}
                    className="inline-flex items-center gap-1 hover:text-[#030403]"
                  >
                    Return <ArrowUpDown size={12} />
                  </button>
                </th>
                <th className="py-3 px-3 text-right">Volatility</th>
                <th className="py-3 px-3">Compliance</th>
                <th className="py-3 px-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E7EAE6]">
              {sortedClients.length === 0 ? (
                <tr>
                  <td colSpan={8} className="py-10 text-center text-sm text-[#575B53]">
                    No clients match your current filter.{" "}
                    {onClearSearch && searchQuery && (
                      <button
                        onClick={onClearSearch}
                        className="ml-1 font-semibold text-[#030403] underline"
                      >
                        Clear search
                      </button>
                    )}
                  </td>
                </tr>
              ) : (
                sortedClients.map((c) => (
                  <tr key={c.id} className="hover:bg-[#F5F6F4]/70 transition">
                    <td className="py-3.5 px-3 font-semibold text-[#030403]">
                      {c.name}
                    </td>
                    <td className="py-3.5 px-3 text-xs font-mono text-[#575B53]">
                      {c.id}
                    </td>
                    <td className="py-3.5 px-3">
                      <StatusBadge status={c.risk_profile} />
                    </td>
                    <td className="py-3.5 px-3 text-right font-semibold tabular-nums">
                      {fmtMoney(c.portfolio_value)}
                    </td>
                    <td
                      className={`py-3.5 px-3 text-right font-semibold tabular-nums ${
                        c.unrealized_return_pct >= 0
                          ? "text-[#1E6B07]"
                          : "text-red-600"
                      }`}
                    >
                      {c.unrealized_return_pct >= 0 ? "+" : ""}
                      {c.unrealized_return_pct}%
                    </td>
                    <td className="py-3.5 px-3 text-right text-[#575B53] tabular-nums">
                      {(c.annualized_volatility * 100).toFixed(1)}%
                    </td>
                    <td className="py-3.5 px-3">
                      <StatusBadge status={c.compliance_status} />
                    </td>
                    <td className="py-3.5 px-3 text-right">
                      <button
                        onClick={() => onSelectClient(c.id)}
                        className="px-2.5 py-1 rounded-lg text-xs font-semibold text-[#030403] hover:bg-[#E7EAE6]/60 transition"
                      >
                        Inspect →
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Lower Section: AI Agent Activity + Compliance Overview & Recent Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="wp-card p-6 lg:col-span-2">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-base font-bold text-[#030403]">AI Agent Activity</h3>
            <button
              onClick={() => onNavigate("agents")}
              className="text-xs font-semibold text-[#575B53] hover:text-[#030403]"
            >
              Open Control Center →
            </button>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {summary.agent_statuses.map((ag) => (
              <div
                key={ag.agent_name}
                className="p-3.5 rounded-2xl bg-[#F5F6F4] border border-[#E7EAE6]"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold text-[#030403] truncate">
                    {ag.agent_name}
                  </span>
                  <StatusBadge status={ag.status} />
                </div>
                <p className="mt-1.5 text-xs text-[#575B53] truncate">{ag.last_task}</p>
                <p className="mt-1 text-[11px] text-[#030403] font-medium truncate">
                  {ag.output_summary}
                </p>
              </div>
            ))}
          </div>
        </div>

        <div className="wp-card p-6 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-base font-bold text-[#030403]">
                Compliance &amp; Audit
              </h3>
              <button
                onClick={() => onNavigate("compliance")}
                className="text-xs font-semibold text-[#575B53] hover:text-[#030403]"
              >
                Test Gate →
              </button>
            </div>
            <div className="grid grid-cols-2 gap-3 mb-4">
              <div className="p-3.5 rounded-2xl bg-[#F5F6F4] border border-[#E7EAE6]">
                <p className="text-[11px] text-[#575B53]">Approved</p>
                <p className="text-xl font-bold text-[#1E6B07] tabular-nums mt-0.5">
                  {summary.approved_trades}
                </p>
              </div>
              <div className="p-3.5 rounded-2xl bg-[#F5F6F4] border border-[#E7EAE6]">
                <p className="text-[11px] text-[#575B53]">Rejected</p>
                <p className="text-xl font-bold text-red-600 tabular-nums mt-0.5">
                  {summary.rejected_trades}
                </p>
              </div>
            </div>
          </div>

          <div className="space-y-2 max-h-48 overflow-y-auto">
            {summary.recent_activity.slice(0, 5).map((act) => (
              <div
                key={act.id}
                className="flex items-center justify-between text-xs py-2 border-b border-[#E7EAE6] last:border-none"
              >
                <div className="truncate pr-2">
                  <span className="font-semibold text-[#030403]">{act.action}</span>
                  <span className="text-[#575B53] ml-1.5 font-mono text-[11px]">
                    {act.client_id || "SYSTEM"}
                  </span>
                </div>
                <StatusBadge status={act.outcome} />
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
