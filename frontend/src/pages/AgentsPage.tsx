import React, { useEffect, useState } from "react";
import { ArrowRight, Play, Bot, AlertCircle } from "lucide-react";
import { api } from "../services/api";
import { StatusBadge } from "../components/StatusBadge";

const PIPELINE_STEPS = [
  "Client Profiling",
  "Market Intelligence",
  "Portfolio Optimization",
  "Risk Validation",
  "Compliance Gate",
  "Execution & Audit",
];

const SCENARIOS = [
  { value: "normal", label: "Normal Market" },
  { value: "bull", label: "Bull Market" },
  { value: "bear", label: "Bear Market" },
  { value: "high_volatility", label: "High Volatility" },
  { value: "rate_shock", label: "Interest Rate Shock" },
  { value: "credit_deterioration", label: "Credit Deterioration" },
  { value: "liquidity_stress", label: "Liquidity Stress" },
  { value: "correlated_decline", label: "Correlated Decline" },
];

export const AgentsPage: React.FC = () => {
  const [executions, setExecutions] = useState<any[]>([]);
  const [clientId, setClientId] = useState("WP-C020");
  const [scenario, setScenario] = useState("normal");
  const [executeTrades, setExecuteTrades] = useState(false);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [lastResult, setLastResult] = useState<any>(null);

  const loadStatus = () => {
    api
      .getAgentsStatus()
      .then(setExecutions)
      .catch((err) => setError(err?.message || "Failed to fetch agent status."));
  };

  useEffect(() => {
    loadStatus();
  }, []);

  const handleRun = async () => {
    setRunning(true);
    setError(null);
    try {
      const res = await api.runAgentWorkflow({
        client_id: clientId.trim(),
        scenario,
        execute_trades: executeTrades,
      });
      setLastResult(res);
      loadStatus();
    } catch (e: any) {
      setError(e?.message || "Agent orchestration failed.");
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-[#030403]">AI Agent Control Center</h2>
          <p className="text-sm text-[#575B53]">
            LangGraph stateful multi-agent orchestration with deterministic safety gates
          </p>
        </div>
      </div>

      {/* Visual LangGraph Pipeline */}
      <div className="wp-card p-6">
        <h3 className="text-sm font-bold text-[#030403] mb-4">
          LangGraph Orchestration Pipeline
        </h3>
        <div className="flex flex-wrap items-center gap-2">
          {PIPELINE_STEPS.map((step, i) => (
            <React.Fragment key={step}>
              <div className="flex items-center gap-2 px-3.5 py-2 rounded-xl bg-[#F5F6F4] border border-[#E7EAE6]">
                <Bot size={15} className="text-[#5BD62A]" />
                <span className="text-xs font-semibold text-[#030403]">{step}</span>
              </div>
              {i < PIPELINE_STEPS.length - 1 && (
                <ArrowRight size={15} className="text-[#AFC0C2]" />
              )}
            </React.Fragment>
          ))}
        </div>

        {/* Trigger Controls */}
        <div className="mt-6 pt-5 border-t border-[#E7EAE6] flex flex-wrap items-end gap-4">
          <div>
            <label className="block text-xs font-medium text-[#575B53] mb-1">
              Target Client
            </label>
            <input
              value={clientId}
              onChange={(e) => setClientId(e.target.value)}
              className="px-3 py-2 rounded-xl border border-[#E7EAE6] bg-[#F5F6F4] text-sm font-mono w-32"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-[#575B53] mb-1">
              Market Scenario
            </label>
            <select
              value={scenario}
              onChange={(e) => setScenario(e.target.value)}
              className="px-3 py-2 rounded-xl border border-[#E7EAE6] bg-[#F5F6F4] text-sm"
            >
              {SCENARIOS.map((s) => (
                <option key={s.value} value={s.value}>
                  {s.label}
                </option>
              ))}
            </select>
          </div>
          <label className="flex items-center gap-2 text-xs font-medium text-[#575B53] pb-2">
            <input
              type="checkbox"
              checked={executeTrades}
              onChange={(e) => setExecuteTrades(e.target.checked)}
              className="rounded"
            />
            Execute approved trades
          </label>
          <button
            onClick={handleRun}
            disabled={running}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-[#030403] text-white text-sm font-semibold hover:bg-[#1b1d1b] disabled:opacity-50"
          >
            <Play size={15} className="text-[#5BD62A]" />
            {running ? "Orchestrating..." : "Run LangGraph Workflow"}
          </button>
        </div>

        {error && (
          <div className="mt-4 p-3 rounded-xl bg-red-50 border border-red-200 flex items-center gap-2 text-xs text-red-700">
            <AlertCircle size={15} />
            <span>{error}</span>
          </div>
        )}

        {lastResult && (
          <div className="mt-5 p-4 rounded-xl bg-[#F5F6F4] border border-[#E7EAE6] text-xs space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-bold text-[#030403]">
                Run {lastResult.run_id} — Client {lastResult.client_id} — Regime: {lastResult.regime}
              </span>
              <span className="font-semibold text-[#1E6B07]">
                Sharpe: {lastResult.optimization?.sharpe_ratio} | Proposed:{" "}
                {lastResult.proposed_trades?.length || 0} | Executed:{" "}
                {lastResult.executed_trades?.length || 0}
              </span>
            </div>
            {lastResult.monitoring_alerts?.length > 0 && (
              <p className="text-amber-700 font-medium">
                Alerts: {lastResult.monitoring_alerts.join(" | ")}
              </p>
            )}
            {lastResult.agent_logs && (
              <div className="overflow-x-auto bg-white rounded-xl border border-[#E7EAE6] p-2">
                <table className="w-full text-left text-[11px]">
                  <thead>
                    <tr className="border-b border-[#E7EAE6] text-[#575B53] uppercase">
                      <th className="py-1.5 px-2">Agent</th>
                      <th className="py-1.5 px-2">Input</th>
                      <th className="py-1.5 px-2">Output</th>
                      <th className="py-1.5 px-2">Next Node</th>
                      <th className="py-1.5 px-2 text-right">Duration</th>
                      <th className="py-1.5 px-2">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E7EAE6]">
                    {lastResult.agent_logs.map((lg: any, idx: number) => (
                      <tr key={idx}>
                        <td className="py-1.5 px-2 font-semibold">{lg.agent_name}</td>
                        <td className="py-1.5 px-2 font-mono text-[#575B53]">{lg.input_summary}</td>
                        <td className="py-1.5 px-2">{lg.output_summary}</td>
                        <td className="py-1.5 px-2 font-mono text-[#575B53]">{lg.next_node}</td>
                        <td className="py-1.5 px-2 text-right">{lg.duration_ms.toFixed(1)} ms</td>
                        <td className="py-1.5 px-2"><StatusBadge status={lg.status} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </div>

      {/* Execution History */}
      <div className="wp-card p-6 overflow-x-auto">
        <h3 className="text-base font-bold mb-4">Recent Agent Executions</h3>
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-[#E7EAE6] text-[#575B53] uppercase">
              <th className="py-2.5 px-3">Run ID</th>
              <th className="py-2.5 px-3">Agent</th>
              <th className="py-2.5 px-3">Client</th>
              <th className="py-2.5 px-3">Task</th>
              <th className="py-2.5 px-3">Output Summary</th>
              <th className="py-2.5 px-3 text-right">Duration</th>
              <th className="py-2.5 px-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E7EAE6]">
            {executions.length === 0 ? (
              <tr>
                <td colSpan={7} className="py-8 text-center text-[#575B53]">
                  No agent executions recorded yet. Trigger a workflow above.
                </td>
              </tr>
            ) : (
              executions.map((ex) => (
                <tr key={ex.id}>
                  <td className="py-2.5 px-3 font-mono text-[#575B53]">{ex.run_id}</td>
                  <td className="py-2.5 px-3 font-semibold text-[#030403]">
                    {ex.agent_name}
                  </td>
                  <td className="py-2.5 px-3 font-mono">{ex.client_id || "—"}</td>
                  <td className="py-2.5 px-3 text-[#575B53]">{ex.task_description}</td>
                  <td className="py-2.5 px-3 text-[#030403]">{ex.output_summary}</td>
                  <td className="py-2.5 px-3 text-right">{ex.duration_ms.toFixed(1)} ms</td>
                  <td className="py-2.5 px-3">
                    <StatusBadge status={ex.status} />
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
