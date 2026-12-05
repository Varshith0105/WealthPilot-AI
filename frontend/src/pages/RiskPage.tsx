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
import { AlertCircle, RefreshCw } from "lucide-react";
import { api } from "../services/api";
import { StatusBadge } from "../components/StatusBadge";

export const RiskPage: React.FC = () => {
  const [risk, setRisk] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  const loadRisk = () => {
    setError(null);
    api
      .getRiskOverview()
      .then(setRisk)
      .catch((err) => setError(err?.message || "Failed to load risk metrics."));
  };

  useEffect(() => {
    loadRisk();
  }, []);

  if (error) {
    return (
      <div className="wp-card p-8 flex flex-col items-center text-center">
        <AlertCircle className="text-red-600 mb-2" size={24} />
        <p className="text-sm font-semibold">{error}</p>
        <button
          onClick={loadRisk}
          className="mt-3 inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#030403] text-white text-xs font-semibold"
        >
          <RefreshCw size={14} /> Retry
        </button>
      </div>
    );
  }

  if (!risk) return <div className="wp-card p-6 text-sm text-[#575B53]">Loading risk metrics...</div>;

  const chartSample = (risk.client_risk_metrics || []).slice(0, 18);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-[#030403]">Risk Management</h2>
        <p className="text-sm text-[#575B53]">
          Portfolio volatility, Sharpe ratio, maximum drawdown, and ceiling utilization
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="wp-card p-5">
          <p className="text-xs text-[#575B53] uppercase">Avg Portfolio Volatility</p>
          <p className="text-2xl font-bold mt-1">{risk.average_volatility_pct}%</p>
        </div>
        <div className="wp-card p-5">
          <p className="text-xs text-[#575B53] uppercase">Average Sharpe Ratio</p>
          <p className="text-2xl font-bold mt-1">{risk.average_sharpe_ratio}</p>
        </div>
        <div className="wp-card p-5">
          <p className="text-xs text-[#575B53] uppercase">Worst Max Drawdown</p>
          <p className="text-2xl font-bold mt-1 text-red-600">
            {risk.worst_drawdown_pct}%
          </p>
        </div>
      </div>

      {/* Dynamic Risk Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="wp-card p-6">
          <h3 className="text-base font-bold mb-1">Volatility vs. Risk Ceiling</h3>
          <p className="text-xs text-[#575B53] mb-4">
            Actual annualized volatility (%) compared against client mandate limit
          </p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartSample}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E7EAE6" vertical={false} />
                <XAxis dataKey="client_id" tick={{ fontSize: 10, fill: "#575B53" }} />
                <YAxis tick={{ fontSize: 11, fill: "#575B53" }} unit="%" />
                <Tooltip formatter={(val: number) => `${val}%`} />
                <Legend wrapperStyle={{ fontSize: "11px" }} />
                <Bar dataKey="volatility_pct" name="Portfolio Vol (%)" fill="#030403" radius={[4, 4, 0, 0]} />
                <Bar dataKey="max_volatility_pct" name="Max Ceiling (%)" fill="#5BD62A" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="wp-card p-6">
          <h3 className="text-base font-bold mb-1">Sharpe Ratio &amp; Liquidity Buffer</h3>
          <p className="text-xs text-[#575B53] mb-4">
            Client cash liquidity (%) vs minimum floor (%)
          </p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartSample}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E7EAE6" vertical={false} />
                <XAxis dataKey="client_id" tick={{ fontSize: 10, fill: "#575B53" }} />
                <YAxis tick={{ fontSize: 11, fill: "#575B53" }} unit="%" />
                <Tooltip formatter={(val: number) => `${val}%`} />
                <Legend wrapperStyle={{ fontSize: "11px" }} />
                <Bar dataKey="cash_pct" name="Cash Liquidity (%)" fill="#46DE67" radius={[4, 4, 0, 0]} />
                <Bar dataKey="min_liquidity_pct" name="Min Floor (%)" fill="#AFC0C2" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {risk.high_utilization_alerts?.length > 0 && (
        <div className="wp-card p-5 border-amber-300 bg-amber-50/40">
          <h3 className="text-sm font-bold text-amber-900 mb-2">
            Threshold Proximity Alerts
          </h3>
          <div className="space-y-1.5 text-xs text-amber-800">
            {risk.high_utilization_alerts.map((al: any) => (
              <div key={al.client_id} className="flex items-center justify-between">
                <span>
                  <strong>{al.client_id}</strong> ({al.client_name}): {al.message}
                </span>
                <StatusBadge status={al.severity} />
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="wp-card p-6 overflow-x-auto">
        <h3 className="text-base font-bold mb-3">Client Risk Limit Utilization</h3>
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-[#E7EAE6] text-[#575B53] uppercase">
              <th className="py-2.5 px-3">Client</th>
              <th className="py-2.5 px-3">Profile</th>
              <th className="py-2.5 px-3 text-right">Volatility</th>
              <th className="py-2.5 px-3 text-right">Ceiling</th>
              <th className="py-2.5 px-3">Utilization</th>
              <th className="py-2.5 px-3 text-right">Sharpe</th>
              <th className="py-2.5 px-3 text-right">Cash %</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E7EAE6]">
            {risk.client_risk_metrics.map((m: any) => (
              <tr key={m.client_id}>
                <td className="py-2.5 px-3 font-semibold">
                  {m.client_id} — {m.client_name}
                </td>
                <td className="py-2.5 px-3">
                  <StatusBadge status={m.risk_profile} />
                </td>
                <td className="py-2.5 px-3 text-right">{m.volatility_pct}%</td>
                <td className="py-2.5 px-3 text-right">{m.max_volatility_pct}%</td>
                <td className="py-2.5 px-3 w-44">
                  <div className="flex items-center gap-2">
                    <div className="flex-1 h-2 rounded-full bg-[#F5F6F4] overflow-hidden">
                      <div
                        className={`h-full rounded-full ${
                          m.risk_utilization_pct > 90 ? "bg-amber-500" : "bg-[#5BD62A]"
                        }`}
                        style={{ width: `${Math.min(100, m.risk_utilization_pct)}%` }}
                      />
                    </div>
                    <span className="font-mono">{m.risk_utilization_pct}%</span>
                  </div>
                </td>
                <td className="py-2.5 px-3 text-right">{m.sharpe_ratio}</td>
                <td className="py-2.5 px-3 text-right">{m.cash_pct}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
