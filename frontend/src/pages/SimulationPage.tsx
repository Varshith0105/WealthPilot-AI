import React, { useEffect, useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Play, Download, AlertCircle } from "lucide-react";
import { api } from "../services/api";
import type { SimulationMonth, SimulationRecord } from "../types/api";
import { StatusBadge } from "../components/StatusBadge";

const SCENARIOS = [
  { value: "normal", label: "Normal Market" },
  { value: "bull", label: "Bull Market" },
  { value: "bear", label: "Bear Market" },
  { value: "high_volatility", label: "High Volatility" },
  { value: "rate_shock", label: "Interest Rate Shock" },
  { value: "credit_deterioration", label: "Credit Deterioration" },
  { value: "liquidity_stress", label: "Liquidity Stress" },
  { value: "correlated_decline", label: "Correlated Asset Decline" },
];

export const SimulationPage: React.FC = () => {
  const [scenario, setScenario] = useState("normal");
  const [seed, setSeed] = useState(42);
  const [months, setMonths] = useState(24);
  const [numClients, setNumClients] = useState(50);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [simulations, setSimulations] = useState<SimulationRecord[]>([]);
  const [selectedSim, setSelectedSim] = useState<SimulationRecord | null>(null);
  const [results, setResults] = useState<SimulationMonth[]>([]);

  const loadSims = async () => {
    const list = await api.getSimulations();
    setSimulations(list);
    if (list.length > 0 && !selectedSim) {
      setSelectedSim(list[0]);
      const res = await api.getSimulationResults(list[0].id);
      setResults(res);
    }
  };

  useEffect(() => {
    loadSims().catch((err) => setError(err?.message || "Failed to load simulations."));
  }, []);

  const handleRun = async () => {
    setRunning(true);
    setError(null);
    const clampedMonths = Math.min(36, Math.max(1, Number(months) || 24));
    const clampedClients = Math.min(50, Math.max(1, Number(numClients) || 50));
    if (clampedMonths !== months) setMonths(clampedMonths);
    if (clampedClients !== numClients) setNumClients(clampedClients);
    try {
      const sim = await api.runSimulation({
        scenario,
        seed: Number(seed) || 42,
        months: clampedMonths,
        num_clients: clampedClients,
      });
      setSelectedSim(sim);
      const res = await api.getSimulationResults(sim.id);
      setResults(res);
      const list = await api.getSimulations();
      setSimulations(list);
    } catch (e: any) {
      setError(e?.message || "Simulation failed.");
    } finally {
      setRunning(false);
    }
  };

  const handleSelectSim = async (sim: SimulationRecord) => {
    setSelectedSim(sim);
    try {
      const res = await api.getSimulationResults(sim.id);
      setResults(res);
    } catch (e: any) {
      setError(e?.message || "Failed to load simulation results.");
    }
  };

  const downloadReport = () => {
    if (!selectedSim) return;
    const payload = { simulation: selectedSim, monthly_results: results };
    const blob = new Blob([JSON.stringify(payload, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${selectedSim.id}_report.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const fmtMoney = (n: number) =>
    new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: "USD",
      maximumFractionDigits: 0,
    }).format(n);

  const riskChartData = results.map((r) => ({
    month: r.month,
    volatility_pct: Number((r.portfolio_volatility * 100).toFixed(2)),
    max_drawdown_pct: Number((r.max_drawdown * 100).toFixed(2)),
    monthly_return_pct: r.monthly_return_pct,
    trades_executed: r.trades_executed,
    trades_rejected: r.trades_rejected,
  }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-[#030403]">Simulation Lab</h2>
          <p className="text-sm text-[#575B53]">
            Reproducible 24-month multi-scenario stress testing across 50 client accounts
          </p>
        </div>
        {selectedSim && (
          <button
            onClick={downloadReport}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-white border border-[#E7EAE6] text-xs font-semibold hover:bg-[#F5F6F4]"
          >
            <Download size={14} />
            Download Simulation Report
          </button>
        )}
      </div>

      {/* Simulation Controls */}
      <div className="wp-card p-6 grid grid-cols-1 md:grid-cols-5 gap-4 items-end">
        <div>
          <label className="block text-xs font-medium text-[#575B53] mb-1">
            Market Scenario
          </label>
          <select
            value={scenario}
            onChange={(e) => setScenario(e.target.value)}
            className="w-full px-3 py-2 rounded-xl border border-[#E7EAE6] bg-[#F5F6F4] text-sm"
          >
            {SCENARIOS.map((s) => (
              <option key={s.value} value={s.value}>
                {s.label}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium text-[#575B53] mb-1">
            Horizon (1–36 Months)
          </label>
          <input
            type="number"
            min={1}
            max={36}
            value={months}
            onChange={(e) => setMonths(Number(e.target.value))}
            className="w-full px-3 py-2 rounded-xl border border-[#E7EAE6] bg-[#F5F6F4] text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-[#575B53] mb-1">
            Clients (1–50)
          </label>
          <input
            type="number"
            min={1}
            max={50}
            value={numClients}
            onChange={(e) => setNumClients(Number(e.target.value))}
            className="w-full px-3 py-2 rounded-xl border border-[#E7EAE6] bg-[#F5F6F4] text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-medium text-[#575B53] mb-1">
            Random Seed
          </label>
          <input
            type="number"
            value={seed}
            onChange={(e) => setSeed(Number(e.target.value))}
            className="w-full px-3 py-2 rounded-xl border border-[#E7EAE6] bg-[#F5F6F4] text-sm"
          />
        </div>
        <button
          onClick={handleRun}
          disabled={running}
          className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-[#030403] text-white text-sm font-semibold hover:bg-[#1a1c1a] disabled:opacity-50"
        >
          <Play size={15} className="text-[#5BD62A]" />
          {running ? "Simulating..." : "Run Simulation"}
        </button>
      </div>

      {error && (
        <div className="wp-card p-4 border-red-200 bg-red-50 flex items-center gap-2 text-xs text-red-700">
          <AlertCircle size={15} />
          <span>{error}</span>
        </div>
      )}

      {selectedSim && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
            <div className="wp-card p-4">
              <p className="text-xs text-[#575B53]">Initial AUM</p>
              <p className="text-lg font-bold mt-1">{fmtMoney(selectedSim.initial_aum)}</p>
            </div>
            <div className="wp-card p-4">
              <p className="text-xs text-[#575B53]">Final AUM</p>
              <p className="text-lg font-bold mt-1">{fmtMoney(selectedSim.final_aum)}</p>
            </div>
            <div className="wp-card p-4">
              <p className="text-xs text-[#575B53]">Trades Executed</p>
              <p className="text-lg font-bold mt-1 text-[#1E6B07]">
                {selectedSim.total_trades_executed}
              </p>
            </div>
            <div className="wp-card p-4">
              <p className="text-xs text-[#575B53]">Trades Rejected</p>
              <p className="text-lg font-bold mt-1 text-red-600">
                {selectedSim.total_trades_rejected}
              </p>
            </div>
            <div className="wp-card p-4">
              <p className="text-xs text-[#575B53]">Compliance Breaches</p>
              <p className="text-lg font-bold mt-1 text-[#1E6B07]">
                {selectedSim.compliance_violations}
              </p>
            </div>
          </div>

          <div className="wp-card p-6">
            <h3 className="text-base font-bold mb-4">
              Monthly AUM Growth — {selectedSim.id} ({selectedSim.scenario}, seed{" "}
              {selectedSim.seed})
            </h3>
            <div className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={results}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#E7EAE6" vertical={false} />
                  <XAxis dataKey="month" tickFormatter={(m) => `M${m}`} />
                  <YAxis
                    tickFormatter={(v) => `$${(v / 1e6).toFixed(1)}M`}
                    width={65}
                  />
                  <Tooltip formatter={(val: number) => fmtMoney(val)} />
                  <Area
                    type="monotone"
                    dataKey="total_aum"
                    name="Total AUM"
                    stroke="#5BD62A"
                    fill="#5BD62A"
                    fillOpacity={0.18}
                    strokeWidth={2.5}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Monthly Trades & Risk Evolution */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="wp-card p-6">
              <h3 className="text-base font-bold mb-4">
                Monthly Executed vs. Rejected Trades
              </h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={riskChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E7EAE6" vertical={false} />
                    <XAxis dataKey="month" tickFormatter={(m) => `M${m}`} tick={{ fontSize: 10 }} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: "11px" }} />
                    <Bar dataKey="trades_executed" name="Executed" fill="#5BD62A" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="trades_rejected" name="Rejected" fill="#DC2626" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="wp-card p-6">
              <h3 className="text-base font-bold mb-4">
                Risk Evolution (Volatility &amp; Max Drawdown %)
              </h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={riskChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#E7EAE6" vertical={false} />
                    <XAxis dataKey="month" tickFormatter={(m) => `M${m}`} tick={{ fontSize: 10 }} />
                    <YAxis tick={{ fontSize: 11 }} unit="%" />
                    <Tooltip formatter={(val: number) => `${val}%`} />
                    <Legend wrapperStyle={{ fontSize: "11px" }} />
                    <Line type="monotone" dataKey="volatility_pct" name="Volatility %" stroke="#030403" strokeWidth={2} dot={false} />
                    <Line type="monotone" dataKey="max_drawdown_pct" name="Max Drawdown %" stroke="#DC2626" strokeWidth={2} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </>
      )}

      {/* Past Simulations */}
      <div className="wp-card p-6 overflow-x-auto">
        <h3 className="text-base font-bold mb-3">Simulation Runs</h3>
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-[#E7EAE6] text-[#575B53] uppercase">
              <th className="py-2 px-3">ID</th>
              <th className="py-2 px-3">Scenario</th>
              <th className="py-2 px-3">Months</th>
              <th className="py-2 px-3">Clients</th>
              <th className="py-2 px-3 text-right">Final AUM</th>
              <th className="py-2 px-3 text-right">Executed</th>
              <th className="py-2 px-3 text-right">Rejected</th>
              <th className="py-2 px-3 text-right">Duration</th>
              <th className="py-2 px-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E7EAE6]">
            {simulations.length === 0 ? (
              <tr>
                <td colSpan={9} className="py-8 text-center text-[#575B53]">
                  No simulation runs recorded yet. Launch a simulation above.
                </td>
              </tr>
            ) : (
              simulations.map((s) => (
                <tr
                  key={s.id}
                  onClick={() => handleSelectSim(s)}
                  className="cursor-pointer hover:bg-[#F5F6F4]"
                >
                  <td className="py-2.5 px-3 font-mono font-semibold">{s.id}</td>
                  <td className="py-2.5 px-3 capitalize">{s.scenario.replace("_", " ")}</td>
                  <td className="py-2.5 px-3">{s.months}</td>
                  <td className="py-2.5 px-3">{s.num_clients}</td>
                  <td className="py-2.5 px-3 text-right font-semibold">
                    {fmtMoney(s.final_aum)}
                  </td>
                  <td className="py-2.5 px-3 text-right text-[#1E6B07] font-semibold">
                    {s.total_trades_executed}
                  </td>
                  <td className="py-2.5 px-3 text-right text-red-600 font-semibold">
                    {s.total_trades_rejected}
                  </td>
                  <td className="py-2.5 px-3 text-right">{s.duration_seconds}s</td>
                  <td className="py-2.5 px-3">
                    <StatusBadge status={s.status} />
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
