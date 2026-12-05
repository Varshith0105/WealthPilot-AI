import React, { useEffect, useState } from "react";
import { ShieldCheck, ShieldX, CheckCircle2, XCircle } from "lucide-react";
import { api } from "../services/api";
import type { TradeValidationResponse } from "../types/api";
import { StatusBadge } from "../components/StatusBadge";

export const CompliancePage: React.FC = () => {
  const [summary, setSummary] = useState<any>(null);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);

  // Interactive Test Console State
  const [clientId, setClientId] = useState("WP-C001");
  const [ticker, setTicker] = useState("CORP_HY");
  const [side, setSide] = useState<"BUY" | "SELL">("BUY");
  const [quantity, setQuantity] = useState("25");
  const [executeIfApproved, setExecuteIfApproved] = useState(true);
  const [testResult, setTestResult] = useState<TradeValidationResponse | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const refresh = () => {
    api.getComplianceSummary().then(setSummary).catch(console.error);
    api.getAuditLogs(50).then(setAuditLogs).catch(console.error);
  };

  useEffect(() => {
    refresh();
  }, []);

  const handleValidate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const res = await api.validateTrade({
        client_id: clientId,
        ticker,
        side,
        quantity: Number(quantity) || 1,
        execute_if_approved: executeIfApproved,
      });
      setTestResult(res);
      refresh();
    } catch (err) {
      console.error(err);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-[#030403]">Compliance Center</h2>
        <p className="text-sm text-[#575B53]">
          Deterministic execution gate enforcing all 10 portfolio safety invariants
        </p>
      </div>

      {summary && (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div className="wp-card p-5">
            <p className="text-xs text-[#575B53] uppercase">Total Validations</p>
            <p className="text-2xl font-bold mt-1">{summary.total_validations}</p>
          </div>
          <div className="wp-card p-5">
            <p className="text-xs text-[#575B53] uppercase">Approved Trades</p>
            <p className="text-2xl font-bold mt-1 text-[#1E6B07]">
              {summary.approved_trades}
            </p>
          </div>
          <div className="wp-card p-5">
            <p className="text-xs text-[#575B53] uppercase">Rejected Attempts</p>
            <p className="text-2xl font-bold mt-1 text-red-600">
              {summary.rejected_trades}
            </p>
          </div>
          <div className="wp-card p-5">
            <p className="text-xs text-[#575B53] uppercase">
              Executed Unsuitable Trades
            </p>
            <p className="text-2xl font-bold mt-1 text-[#1E6B07]">
              {summary.executed_unsuitable_trades}
            </p>
          </div>
        </div>
      )}

      {/* Interactive Compliance Test Console */}
      <div className="wp-card p-6">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
          <div>
            <h3 className="text-base font-bold text-[#030403]">
              Deterministic Compliance Gate Test Console
            </h3>
            <p className="text-xs text-[#575B53]">
              Submit valid or adversarial trade requests (e.g., WP-C001 BUY CORP_HY) to verify live rejection
            </p>
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => {
                setClientId("WP-C001");
                setTicker("CORP_HY");
                setSide("BUY");
                setQuantity("25");
              }}
              className="px-3 py-1.5 rounded-lg bg-red-50 text-red-700 text-xs font-semibold border border-red-200"
            >
              Preset: Prohibited Asset
            </button>
            <button
              type="button"
              onClick={() => {
                setClientId("WP-C001");
                setTicker("EQ_US");
                setSide("BUY");
                setQuantity("5000");
              }}
              className="px-3 py-1.5 rounded-lg bg-red-50 text-red-700 text-xs font-semibold border border-red-200"
            >
              Preset: Cash & Equity Breach
            </button>
            <button
              type="button"
              onClick={() => {
                setClientId("WP-C020");
                setTicker("GOV_SHORT");
                setSide("BUY");
                setQuantity("5");
              }}
              className="px-3 py-1.5 rounded-lg bg-[#5BD62A]/15 text-[#1E6B07] text-xs font-semibold border border-[#5BD62A]/30"
            >
              Preset: Valid Trade
            </button>
          </div>
        </div>

        <form onSubmit={handleValidate} className="grid grid-cols-2 md:grid-cols-6 gap-3 items-end">
          <div>
            <label className="block text-xs font-medium text-[#575B53] mb-1">
              Client ID
            </label>
            <input
              value={clientId}
              onChange={(e) => setClientId(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-[#E7EAE6] bg-[#F5F6F4] text-sm font-mono"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-[#575B53] mb-1">
              Asset Ticker
            </label>
            <select
              value={ticker}
              onChange={(e) => setTicker(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-[#E7EAE6] bg-[#F5F6F4] text-sm"
            >
              <option value="CORP_HY">CORP_HY (High Yield)</option>
              <option value="EQ_US">EQ_US (US Equity)</option>
              <option value="EQ_GLB">EQ_GLB (Global Equity)</option>
              <option value="GOV_10Y">GOV_10Y (10Y Bond)</option>
              <option value="GOV_SHORT">GOV_SHORT (Short Bond)</option>
              <option value="CORP_IG">CORP_IG (IG Bond)</option>
              <option value="GOLD_SPOT">GOLD_SPOT (Gold)</option>
              <option value="LIQ_MMF">LIQ_MMF (Liquid)</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-[#575B53] mb-1">Side</label>
            <select
              value={side}
              onChange={(e) => setSide(e.target.value as "BUY" | "SELL")}
              className="w-full px-3 py-2 rounded-xl border border-[#E7EAE6] bg-[#F5F6F4] text-sm"
            >
              <option value="BUY">BUY</option>
              <option value="SELL">SELL</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-[#575B53] mb-1">
              Quantity
            </label>
            <input
              type="number"
              step="0.01"
              value={quantity}
              onChange={(e) => setQuantity(e.target.value)}
              className="w-full px-3 py-2 rounded-xl border border-[#E7EAE6] bg-[#F5F6F4] text-sm"
            />
          </div>
          <label className="flex items-center gap-2 text-xs text-[#575B53] pb-2.5">
            <input
              type="checkbox"
              checked={executeIfApproved}
              onChange={(e) => setExecuteIfApproved(e.target.checked)}
            />
            Execute if approved
          </label>
          <button
            type="submit"
            disabled={submitting}
            className="px-4 py-2.5 rounded-xl bg-[#030403] text-white text-sm font-semibold hover:bg-[#1a1c1a] disabled:opacity-50"
          >
            {submitting ? "Checking..." : "Validate Trade"}
          </button>
        </form>

        {testResult && (
          <div
            className={`mt-5 p-4 rounded-xl border ${
              testResult.approved
                ? "bg-[#5BD62A]/10 border-[#5BD62A]/40"
                : "bg-red-50 border-red-200"
            }`}
          >
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2">
                {testResult.approved ? (
                  <ShieldCheck className="text-[#1E6B07]" size={20} />
                ) : (
                  <ShieldX className="text-red-700" size={20} />
                )}
                <span className="font-bold text-sm">
                  Decision: {testResult.decision}{" "}
                  {testResult.executed ? `(Executed: ${testResult.trade_id})` : ""}
                </span>
              </div>
              <span className="text-xs font-mono text-[#575B53]">
                Est. Net: ${testResult.net_amount.toLocaleString()}
              </span>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
              {testResult.rule_checks.map((rc) => (
                <div
                  key={rc.rule_code}
                  className="flex items-start gap-2 text-xs bg-white/80 p-2.5 rounded-lg border border-[#E7EAE6]"
                >
                  {rc.passed ? (
                    <CheckCircle2 size={14} className="text-[#1E6B07] shrink-0 mt-0.5" />
                  ) : (
                    <XCircle size={14} className="text-red-600 shrink-0 mt-0.5" />
                  )}
                  <div>
                    <span className="font-mono font-semibold">{rc.rule_code}: </span>
                    <span className="text-[#575B53]">{rc.message}</span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      {/* Tamper-Evident Audit Log */}
      <div className="wp-card p-6 overflow-x-auto">
        <h3 className="text-base font-bold mb-3">
          Tamper-Evident Hash-Chained Audit Log
        </h3>
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-[#E7EAE6] text-[#575B53] uppercase">
              <th className="py-2.5 px-3">ID</th>
              <th className="py-2.5 px-3">Event</th>
              <th className="py-2.5 px-3">Client</th>
              <th className="py-2.5 px-3">Action</th>
              <th className="py-2.5 px-3">Outcome</th>
              <th className="py-2.5 px-3">SHA-256 Hash</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E7EAE6]">
            {auditLogs.slice(0, 15).map((log) => (
              <tr key={log.id}>
                <td className="py-2.5 px-3 font-mono">{log.id}</td>
                <td className="py-2.5 px-3 font-semibold">{log.event_type}</td>
                <td className="py-2.5 px-3 font-mono">{log.client_id || "SYSTEM"}</td>
                <td className="py-2.5 px-3">{log.action}</td>
                <td className="py-2.5 px-3">
                  <StatusBadge status={log.outcome} />
                </td>
                <td className="py-2.5 px-3 font-mono text-[11px] text-[#575B53]">
                  {log.payload_hash.slice(0, 18)}...
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
