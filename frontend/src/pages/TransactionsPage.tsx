import React, { useEffect, useState } from "react";
import { Download } from "lucide-react";
import { api } from "../services/api";
import type { TradeRecord } from "../types/api";
import { StatusBadge } from "../components/StatusBadge";

export const TransactionsPage: React.FC = () => {
  const [trades, setTrades] = useState<TradeRecord[]>([]);
  const [statusFilter, setStatusFilter] = useState("ALL");

  useEffect(() => {
    api.getTransactions({ status: statusFilter }).then(setTrades).catch(console.error);
  }, [statusFilter]);

  const exportCsv = () => {
    const header = "TradeID,ClientID,Ticker,Side,Quantity,Price,NetAmount,Status,Decision,Timestamp\n";
    const rows = trades
      .map(
        (t) =>
          `${t.id},${t.client_id},${t.ticker},${t.side},${t.quantity},${t.price},${t.net_amount},${t.status},${t.compliance_decision},${t.created_at}`
      )
      .join("\n");
    const blob = new Blob([header + rows], { type: "text/csv" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "wealthpilot_audit_trades.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-[#030403]">Transactions & Audit</h2>
          <p className="text-sm text-[#575B53]">
            Immutable execution ledger with idempotency keys and compliance decisions
          </p>
        </div>
        <div className="flex items-center gap-2">
          {["ALL", "EXECUTED", "REJECTED"].map((st) => (
            <button
              key={st}
              onClick={() => setStatusFilter(st)}
              className={`px-3.5 py-1.5 rounded-xl text-xs font-semibold border ${
                statusFilter === st
                  ? "bg-[#030403] text-white border-[#030403]"
                  : "bg-white text-[#575B53] border-[#E7EAE6]"
              }`}
            >
              {st}
            </button>
          ))}
          <button
            onClick={exportCsv}
            className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-white border border-[#E7EAE6] text-xs font-semibold hover:bg-[#F5F6F4]"
          >
            <Download size={14} />
            Export CSV
          </button>
        </div>
      </div>

      <div className="wp-card p-6 overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-[#E7EAE6] text-[#575B53] uppercase">
              <th className="py-2.5 px-3">Trade ID</th>
              <th className="py-2.5 px-3">Client</th>
              <th className="py-2.5 px-3">Asset</th>
              <th className="py-2.5 px-3">Side</th>
              <th className="py-2.5 px-3 text-right">Qty</th>
              <th className="py-2.5 px-3 text-right">Price</th>
              <th className="py-2.5 px-3 text-right">Cost</th>
              <th className="py-2.5 px-3">Status</th>
              <th className="py-2.5 px-3">Compliance</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E7EAE6]">
            {trades.length === 0 ? (
              <tr>
                <td colSpan={9} className="py-8 text-center text-[#575B53]">
                  No transactions recorded yet. Run a simulation or test a trade in Compliance Center.
                </td>
              </tr>
            ) : (
              trades.map((t) => (
                <tr key={t.id}>
                  <td className="py-2.5 px-3 font-mono font-semibold">{t.id}</td>
                  <td className="py-2.5 px-3 font-mono">{t.client_id}</td>
                  <td className="py-2.5 px-3 font-semibold">{t.ticker}</td>
                  <td className="py-2.5 px-3">{t.side}</td>
                  <td className="py-2.5 px-3 text-right">{t.quantity.toFixed(2)}</td>
                  <td className="py-2.5 px-3 text-right">${t.price.toFixed(2)}</td>
                  <td className="py-2.5 px-3 text-right">${t.transaction_cost.toFixed(2)}</td>
                  <td className="py-2.5 px-3">
                    <StatusBadge status={t.status} />
                  </td>
                  <td className="py-2.5 px-3 max-w-xs truncate text-[#575B53]">
                    {t.rejection_reason || t.compliance_decision}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
