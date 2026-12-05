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
import { AlertCircle } from "lucide-react";
import { api } from "../services/api";

export const ReportsPage: React.FC = () => {
  const [perf, setPerf] = useState<any>(null);
  const [comp, setComp] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.getPerformanceReport(), api.getComplianceReport()])
      .then(([p, c]) => {
        setPerf(p);
        setComp(c);
      })
      .catch((err) => setError(err?.message || "Failed to load reports."));
  }, []);

  const fmtMoney = (n: number) =>
    new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: "USD",
      maximumFractionDigits: 0,
    }).format(n);

  const profileChartData = perf
    ? Object.entries(perf.profile_performance).map(([prof, info]: [string, any]) => ({
        profile: prof.charAt(0).toUpperCase() + prof.slice(1),
        avg_return_pct: info.avg_return_pct,
        avg_volatility_pct: info.avg_volatility_pct ?? 0,
        avg_sharpe: info.avg_sharpe ?? 0,
      }))
    : [];

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-[#030403]">Reports &amp; Governance</h2>
        <p className="text-sm text-[#575B53]">
          Aggregated performance, risk-profile comparisons, and deterministic compliance verification summaries
        </p>
      </div>

      {error && (
        <div className="wp-card p-4 border-red-200 bg-red-50 flex items-center gap-2 text-xs text-red-700">
          <AlertCircle size={15} />
          <span>{error}</span>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="wp-card p-6">
          <h3 className="text-base font-bold mb-4">Performance by Risk Profile</h3>
          {perf ? (
            <div className="space-y-3">
              {Object.entries(perf.profile_performance).map(([prof, info]: [string, any]) => (
                <div
                  key={prof}
                  className="flex items-center justify-between p-3 rounded-xl bg-[#F5F6F4] border border-[#E7EAE6]"
                >
                  <div>
                    <p className="text-sm font-bold capitalize">{prof}</p>
                    <p className="text-xs text-[#575B53]">
                      {info.count} accounts | AUM {fmtMoney(info.total_aum || 0)}
                    </p>
                  </div>
                  <div className="text-right">
                    <span
                      className={`text-base font-bold ${
                        info.avg_return_pct >= 0 ? "text-[#1E6B07]" : "text-red-600"
                      }`}
                    >
                      {info.avg_return_pct >= 0 ? "+" : ""}
                      {info.avg_return_pct}%
                    </span>
                    <p className="text-[11px] text-[#575B53]">
                      Sharpe {info.avg_sharpe ?? "—"} | Vol {info.avg_volatility_pct ?? "—"}%
                    </p>
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-xs text-[#575B53]">Loading...</p>
          )}
        </div>

        <div className="wp-card p-6">
          <h3 className="text-base font-bold mb-4">Compliance Audit Summary</h3>
          {comp ? (
            <div className="grid grid-cols-2 gap-3">
              <div className="p-3.5 rounded-xl bg-[#F5F6F4]">
                <p className="text-xs text-[#575B53]">Trades Evaluated</p>
                <p className="text-xl font-bold">{comp.total_trades_evaluated}</p>
              </div>
              <div className="p-3.5 rounded-xl bg-[#F5F6F4]">
                <p className="text-xs text-[#575B53]">Executed</p>
                <p className="text-xl font-bold text-[#1E6B07]">{comp.executed_trades}</p>
              </div>
              <div className="p-3.5 rounded-xl bg-[#F5F6F4]">
                <p className="text-xs text-[#575B53]">Rejected</p>
                <p className="text-xl font-bold text-red-600">{comp.rejected_trades}</p>
              </div>
              <div className="p-3.5 rounded-xl bg-[#F5F6F4]">
                <p className="text-xs text-[#575B53]">Audit Entries</p>
                <p className="text-xl font-bold">{comp.audit_log_entries}</p>
              </div>
            </div>
          ) : (
            <p className="text-xs text-[#575B53]">Loading...</p>
          )}
        </div>
      </div>

      {/* Risk Profile Comparison Chart */}
      {profileChartData.length > 0 && (
        <div className="wp-card p-6">
          <h3 className="text-base font-bold mb-1">
            Risk Profile Return vs. Realized Volatility (%)
          </h3>
          <p className="text-xs text-[#575B53] mb-4">{perf?.synthetic_data_label}</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={profileChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E7EAE6" vertical={false} />
                <XAxis dataKey="profile" tick={{ fontSize: 12 }} />
                <YAxis tick={{ fontSize: 11 }} unit="%" />
                <Tooltip formatter={(val: number) => `${val}%`} />
                <Legend wrapperStyle={{ fontSize: "11px" }} />
                <Bar dataKey="avg_return_pct" name="Avg Return (%)" fill="#5BD62A" radius={[6, 6, 0, 0]} />
                <Bar dataKey="avg_volatility_pct" name="Avg Volatility (%)" fill="#030403" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Recent Simulation Summaries */}
      {perf?.recent_simulations && perf.recent_simulations.length > 0 && (
        <div className="wp-card p-6 overflow-x-auto">
          <h3 className="text-base font-bold mb-3">Recent Simulation Summaries</h3>
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[#E7EAE6] text-[#575B53] uppercase">
                <th className="py-2 px-3">Simulation ID</th>
                <th className="py-2 px-3">Scenario</th>
                <th className="py-2 px-3">Months</th>
                <th className="py-2 px-3 text-right">Initial AUM</th>
                <th className="py-2 px-3 text-right">Final AUM</th>
                <th className="py-2 px-3 text-right">Return</th>
                <th className="py-2 px-3 text-right">Executed / Rejected</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E7EAE6]">
              {perf.recent_simulations.map((s: any) => (
                <tr key={s.id}>
                  <td className="py-2.5 px-3 font-mono font-semibold">{s.id}</td>
                  <td className="py-2.5 px-3 capitalize">{s.scenario.replace("_", " ")}</td>
                  <td className="py-2.5 px-3">{s.months}</td>
                  <td className="py-2.5 px-3 text-right">{fmtMoney(s.initial_aum)}</td>
                  <td className="py-2.5 px-3 text-right font-semibold">{fmtMoney(s.final_aum)}</td>
                  <td
                    className={`py-2.5 px-3 text-right font-semibold ${
                      s.return_pct >= 0 ? "text-[#1E6B07]" : "text-red-600"
                    }`}
                  >
                    {s.return_pct >= 0 ? "+" : ""}
                    {s.return_pct}%
                  </td>
                  <td className="py-2.5 px-3 text-right">
                    {s.trades_executed} / {s.trades_rejected}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};
