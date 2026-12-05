import React, { useEffect, useState } from "react";
import { api } from "../services/api";
import type { ClientDetail, ClientSummary } from "../types/api";
import { StatusBadge } from "../components/StatusBadge";
import { X } from "lucide-react";

interface ClientsPageProps {
  searchQuery: string;
  initialClientId?: string | null;
}

export const ClientsPage: React.FC<ClientsPageProps> = ({
  searchQuery,
  initialClientId,
}) => {
  const [clients, setClients] = useState<ClientSummary[]>([]);
  const [riskFilter, setRiskFilter] = useState<string>("all");
  const [selected, setSelected] = useState<ClientDetail | null>(null);

  useEffect(() => {
    api
      .getClients({ page: 1, page_size: 50, search: searchQuery, risk_profile: riskFilter })
      .then((res) => setClients(res.items))
      .catch(console.error);
  }, [searchQuery, riskFilter]);

  useEffect(() => {
    if (initialClientId) {
      api.getClientDetail(initialClientId).then(setSelected).catch(console.error);
    }
  }, [initialClientId]);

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
          <h2 className="text-2xl font-bold text-[#030403]">Client Management</h2>
          <p className="text-sm text-[#575B53]">
            50 isolated synthetic client accounts with distinct risk profiles & mandates
          </p>
        </div>
        <div className="flex items-center gap-2">
          {["all", "conservative", "moderate", "aggressive"].map((rf) => (
            <button
              key={rf}
              onClick={() => setRiskFilter(rf)}
              className={`px-3.5 py-1.5 rounded-xl text-xs font-semibold capitalize border transition ${
                riskFilter === rf
                  ? "bg-[#030403] text-white border-[#030403]"
                  : "bg-white text-[#575B53] border-[#E7EAE6] hover:bg-[#F5F6F4]"
              }`}
            >
              {rf}
            </button>
          ))}
        </div>
      </div>

      <div className="wp-card p-6 overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-[#E7EAE6] text-xs text-[#575B53] uppercase">
              <th className="py-3 px-3">Client</th>
              <th className="py-3 px-3">ID</th>
              <th className="py-3 px-3">Risk Profile</th>
              <th className="py-3 px-3">Horizon</th>
              <th className="py-3 px-3 text-right">Portfolio Value</th>
              <th className="py-3 px-3 text-right">Cash</th>
              <th className="py-3 px-3 text-right">Return</th>
              <th className="py-3 px-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E7EAE6]">
            {clients.map((c) => (
              <tr
                key={c.id}
                onClick={() => api.getClientDetail(c.id).then(setSelected)}
                className="cursor-pointer hover:bg-[#F5F6F4] transition"
              >
                <td className="py-3 px-3">
                  <p className="font-semibold text-[#030403]">{c.name}</p>
                  <p className="text-xs text-[#575B53]">{c.investment_objective}</p>
                </td>
                <td className="py-3 px-3 font-mono text-xs text-[#575B53]">{c.id}</td>
                <td className="py-3 px-3">
                  <StatusBadge status={c.risk_profile} />
                </td>
                <td className="py-3 px-3 text-xs text-[#575B53]">
                  {c.investment_horizon_years} yrs
                </td>
                <td className="py-3 px-3 text-right font-semibold">
                  {fmtMoney(c.portfolio_value)}
                </td>
                <td className="py-3 px-3 text-right text-[#575B53]">
                  {fmtMoney(c.cash_balance)}
                </td>
                <td
                  className={`py-3 px-3 text-right font-semibold ${
                    c.unrealized_return_pct >= 0 ? "text-[#1E6B07]" : "text-red-600"
                  }`}
                >
                  {c.unrealized_return_pct >= 0 ? "+" : ""}
                  {c.unrealized_return_pct}%
                </td>
                <td className="py-3 px-3">
                  <StatusBadge status={c.compliance_status} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Client Detail Modal */}
      {selected && (
        <div className="fixed inset-0 z-50 bg-black/30 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl border border-[#E7EAE6] max-w-3xl w-full max-h-[88vh] overflow-y-auto p-6 shadow-xl">
            <div className="flex items-start justify-between border-b border-[#E7EAE6] pb-4">
              <div>
                <div className="flex items-center gap-2.5">
                  <h3 className="text-xl font-bold text-[#030403]">{selected.name}</h3>
                  <StatusBadge status={selected.risk_profile} />
                </div>
                <p className="text-xs text-[#575B53] mt-1">
                  {selected.id} • {selected.email} • {selected.investment_objective}
                </p>
              </div>
              <button
                onClick={() => setSelected(null)}
                className="p-1.5 rounded-xl hover:bg-[#F5F6F4]"
              >
                <X size={18} />
              </button>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 my-4">
              <div className="p-3 rounded-xl bg-[#F5F6F4]">
                <p className="text-[11px] text-[#575B53]">Total Value</p>
                <p className="text-base font-bold">{fmtMoney(selected.portfolio_value)}</p>
              </div>
              <div className="p-3 rounded-xl bg-[#F5F6F4]">
                <p className="text-[11px] text-[#575B53]">Cash Balance</p>
                <p className="text-base font-bold">{fmtMoney(selected.cash_balance)}</p>
              </div>
              <div className="p-3 rounded-xl bg-[#F5F6F4]">
                <p className="text-[11px] text-[#575B53]">Max Equity</p>
                <p className="text-base font-bold">
                  {(selected.constraints.max_equity_pct * 100).toFixed(0)}%
                </p>
              </div>
              <div className="p-3 rounded-xl bg-[#F5F6F4]">
                <p className="text-[11px] text-[#575B53]">Max Volatility</p>
                <p className="text-base font-bold">
                  {(selected.constraints.max_volatility * 100).toFixed(1)}%
                </p>
              </div>
            </div>

            {selected.constraints.prohibited_assets.length > 0 && (
              <div className="mb-4 p-3 rounded-xl bg-red-50 border border-red-200 text-xs text-red-800">
                <strong>Prohibited Assets:</strong>{" "}
                {selected.constraints.prohibited_assets.join(", ")}
              </div>
            )}

            <h4 className="text-sm font-bold text-[#030403] mb-2">Current Holdings</h4>
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-[#E7EAE6] text-[#575B53]">
                  <th className="py-2">Ticker</th>
                  <th className="py-2">Asset</th>
                  <th className="py-2 text-right">Qty</th>
                  <th className="py-2 text-right">Price</th>
                  <th className="py-2 text-right">Value</th>
                  <th className="py-2 text-right">Weight</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E7EAE6]">
                {selected.holdings.map((h) => (
                  <tr key={h.ticker}>
                    <td className="py-2 font-mono font-semibold">{h.ticker}</td>
                    <td className="py-2 text-[#575B53]">{h.name}</td>
                    <td className="py-2 text-right">{h.quantity.toFixed(2)}</td>
                    <td className="py-2 text-right">${h.market_price.toFixed(2)}</td>
                    <td className="py-2 text-right font-semibold">
                      {fmtMoney(h.market_value)}
                    </td>
                    <td className="py-2 text-right">{(h.weight * 100).toFixed(1)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
