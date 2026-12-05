import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../services/api";
import type { PortfolioDetail } from "../types/api";
import { StatusBadge } from "../components/StatusBadge";

export const PortfoliosPage: React.FC = () => {
  const [portfolios, setPortfolios] = useState<PortfolioDetail[]>([]);
  const [selectedId, setSelectedId] = useState("WP-C001");
  const [compareId, setCompareId] = useState("WP-C040");

  useEffect(() => {
    api.getPortfolios().then(setPortfolios).catch(console.error);
  }, []);

  const primary = portfolios.find((p) => p.client_id === selectedId);
  const secondary = portfolios.find((p) => p.client_id === compareId);

  const allocData = primary
    ? Object.keys(primary.category_allocation).map((cat) => ({
        category: cat.replace("_", " ").toUpperCase(),
        Actual: primary.category_allocation[cat] || 0,
        Target: primary.target_allocation[cat] || 0,
        Compare: secondary ? secondary.category_allocation[cat] || 0 : 0,
      }))
    : [];

  const fmtMoney = (n: number) =>
    new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: "USD",
      maximumFractionDigits: 0,
    }).format(n);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-[#030403]">Portfolio Management</h2>
          <p className="text-sm text-[#575B53]">
            Inspect actual vs. target allocations, risk-adjusted returns, and compare clients
          </p>
        </div>
        <div className="flex items-center gap-3">
          <select
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
            className="px-3 py-2 rounded-xl bg-white border border-[#E7EAE6] text-sm font-medium"
          >
            {portfolios.map((p) => (
              <option key={p.client_id} value={p.client_id}>
                {p.client_id} — {p.client_name} ({p.risk_profile})
              </option>
            ))}
          </select>
          <span className="text-xs text-[#575B53] font-semibold">vs</span>
          <select
            value={compareId}
            onChange={(e) => setCompareId(e.target.value)}
            className="px-3 py-2 rounded-xl bg-white border border-[#E7EAE6] text-sm font-medium"
          >
            {portfolios.map((p) => (
              <option key={p.client_id} value={p.client_id}>
                {p.client_id} — {p.client_name} ({p.risk_profile})
              </option>
            ))}
          </select>
        </div>
      </div>

      {primary && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
            <div className="wp-card p-4">
              <p className="text-xs text-[#575B53]">Total Value</p>
              <p className="text-xl font-bold mt-1">{fmtMoney(primary.total_value)}</p>
            </div>
            <div className="wp-card p-4">
              <p className="text-xs text-[#575B53]">Cash Balance</p>
              <p className="text-xl font-bold mt-1">{fmtMoney(primary.cash_balance)}</p>
            </div>
            <div className="wp-card p-4">
              <p className="text-xs text-[#575B53]">Volatility</p>
              <p className="text-xl font-bold mt-1">
                {(primary.annualized_volatility * 100).toFixed(2)}%
              </p>
            </div>
            <div className="wp-card p-4">
              <p className="text-xs text-[#575B53]">Sharpe Ratio</p>
              <p className="text-xl font-bold mt-1">{primary.sharpe_ratio.toFixed(2)}</p>
            </div>
            <div className="wp-card p-4">
              <p className="text-xs text-[#575B53]">Max Drawdown</p>
              <p className="text-xl font-bold mt-1 text-red-600">
                {(primary.max_drawdown * 100).toFixed(2)}%
              </p>
            </div>
          </div>

          <div className="wp-card p-6">
            <h3 className="text-base font-bold mb-4">
              Allocation Comparison: {primary.client_id} (Actual & Target) vs {compareId}
            </h3>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={allocData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E7EAE6" vertical={false} />
                  <XAxis dataKey="category" tick={{ fontSize: 11, fill: "#575B53" }} />
                  <YAxis tick={{ fontSize: 11, fill: "#575B53" }} unit="%" />
                  <Tooltip />
                  <Legend />
                  <Bar dataKey="Actual" fill="#030403" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="Target" fill="#5BD62A" radius={[6, 6, 0, 0]} />
                  <Bar dataKey="Compare" fill="#AFC0C2" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="wp-card p-6 overflow-x-auto">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-base font-bold">Holdings Breakdown ({primary.client_id})</h3>
              <StatusBadge status={primary.compliance_status} />
            </div>
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-[#E7EAE6] text-xs text-[#575B53] uppercase">
                  <th className="py-2.5 px-3">Ticker</th>
                  <th className="py-2.5 px-3">Name</th>
                  <th className="py-2.5 px-3">Category</th>
                  <th className="py-2.5 px-3 text-right">Quantity</th>
                  <th className="py-2.5 px-3 text-right">Price</th>
                  <th className="py-2.5 px-3 text-right">Value</th>
                  <th className="py-2.5 px-3 text-right">Weight</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E7EAE6]">
                {primary.holdings.map((h) => (
                  <tr key={h.ticker}>
                    <td className="py-2.5 px-3 font-mono font-semibold">{h.ticker}</td>
                    <td className="py-2.5 px-3">{h.name}</td>
                    <td className="py-2.5 px-3 text-xs uppercase text-[#575B53]">
                      {h.category}
                    </td>
                    <td className="py-2.5 px-3 text-right">{h.quantity.toFixed(2)}</td>
                    <td className="py-2.5 px-3 text-right">${h.market_price.toFixed(2)}</td>
                    <td className="py-2.5 px-3 text-right font-semibold">
                      {fmtMoney(h.market_value)}
                    </td>
                    <td className="py-2.5 px-3 text-right">
                      {(h.weight * 100).toFixed(2)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
};
