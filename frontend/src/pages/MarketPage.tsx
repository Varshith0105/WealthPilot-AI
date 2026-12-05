import React, { useEffect, useState } from "react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertCircle, RefreshCw } from "lucide-react";
import { api } from "../services/api";
import { StatusBadge } from "../components/StatusBadge";

const LINE_COLORS = [
  "#030403",
  "#5BD62A",
  "#46DE67",
  "#575B53",
  "#AFC0C2",
  "#2563EB",
  "#D97706",
  "#DC2626",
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

export const MarketPage: React.FC = () => {
  const [scenario, setScenario] = useState("normal");
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadMarket = (scen: string) => {
    setLoading(true);
    setError(null);
    api
      .getMarketOverview(scen)
      .then(setData)
      .catch((err) => setError(err?.message || "Failed to load market intelligence."))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadMarket(scenario);
  }, [scenario]);

  if (loading && !data) {
    return <div className="wp-card p-6 text-sm text-[#575B53]">Loading market intelligence...</div>;
  }

  if (error && !data) {
    return (
      <div className="wp-card p-8 flex flex-col items-center text-center">
        <AlertCircle className="text-red-600 mb-2" size={24} />
        <p className="text-sm font-semibold text-[#030403]">Failed to load market data</p>
        <p className="text-xs text-[#575B53] mt-1 mb-4">{error}</p>
        <button
          onClick={() => loadMarket(scenario)}
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-[#030403] text-white text-xs font-semibold"
        >
          <RefreshCw size={14} /> Retry
        </button>
      </div>
    );
  }

  const allTickers = data.assets.map((a: any) => a.ticker);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold text-[#030403]">Market Intelligence</h2>
          <p className="text-sm text-[#575B53]">
            Correlated synthetic asset universe, KMeans regime classification, and Ridge forward projections
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <select
            value={scenario}
            onChange={(e) => setScenario(e.target.value)}
            aria-label="Market Scenario"
            className="px-3 py-2 rounded-xl bg-white border border-[#E7EAE6] text-xs font-semibold"
          >
            {SCENARIOS.map((s) => (
              <option key={s.value} value={s.value}>
                {s.label}
              </option>
            ))}
          </select>
          <div className="flex items-center gap-2">
            <span className="text-xs font-medium text-[#575B53]">KMeans Regime:</span>
            <StatusBadge status={data.regime} />
          </div>
        </div>
      </div>

      {/* Historical Price Trajectories & Volatility Trends */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="wp-card p-6">
          <h3 className="text-base font-bold mb-1">
            2-Year Synthetic Asset Price Trajectories ({scenario})
          </h3>
          <p className="text-xs text-[#575B53] mb-4">{data.synthetic_data_label}</p>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.price_history}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E7EAE6" vertical={false} />
                <XAxis dataKey="date" tick={{ fontSize: 10, fill: "#575B53" }} />
                <YAxis tick={{ fontSize: 11, fill: "#575B53" }} />
                <Tooltip />
                <Legend wrapperStyle={{ fontSize: "11px" }} />
                {allTickers.map((t: string, i: number) => (
                  <Line
                    key={t}
                    type="monotone"
                    dataKey={t}
                    stroke={LINE_COLORS[i % LINE_COLORS.length]}
                    dot={false}
                    strokeWidth={1.8}
                  />
                ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="wp-card p-6">
          <h3 className="text-base font-bold mb-1">
            Rolling 21-Day Annualized Volatility Trends
          </h3>
          <p className="text-xs text-[#575B53] mb-4">
            Realized annualized volatility (%) for US Equity, 10Y Treasury, and Equal-Weight Market
          </p>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.volatility_series || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E7EAE6" vertical={false} />
                <XAxis dataKey="date" tick={{ fontSize: 10, fill: "#575B53" }} />
                <YAxis tick={{ fontSize: 11, fill: "#575B53" }} unit="%" />
                <Tooltip formatter={(val: number) => `${val}%`} />
                <Legend wrapperStyle={{ fontSize: "11px" }} />
                <Line type="monotone" dataKey="market_vol" name="Market Avg" stroke="#030403" dot={false} strokeWidth={2} />
                <Line type="monotone" dataKey="equity_vol" name="EQ_US" stroke="#5BD62A" dot={false} strokeWidth={2} />
                <Line type="monotone" dataKey="bond_vol" name="GOV_10Y" stroke="#575B53" dot={false} strokeWidth={1.8} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* 21-Day Statistical / Ridge Regression Forecasts */}
      {data.forecasts && data.forecasts.length > 0 && (
        <div className="wp-card p-6 overflow-x-auto">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <div>
              <h3 className="text-base font-bold">
                21-Day Statistical Forward Projections (Ridge Regression)
              </h3>
              <p className="text-xs text-[#575B53]">
                Out-of-sample walk-forward evaluated on synthetic GBM series with 95% empirical prediction intervals — not live market guarantees
              </p>
            </div>
            <span className="text-[11px] font-mono text-[#575B53]">
              Timestamp: {new Date(data.forecasts[0].prediction_timestamp).toLocaleString()}
            </span>
          </div>
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[#E7EAE6] text-[#575B53] uppercase">
                <th className="py-2.5 px-3">Asset</th>
                <th className="py-2.5 px-3 text-right">Observed Price</th>
                <th className="py-2.5 px-3 text-right">21D Forecast</th>
                <th className="py-2.5 px-3 text-right">95% Empirical Interval</th>
                <th className="py-2.5 px-3 text-right">21D Exp. Return</th>
                <th className="py-2.5 px-3 text-right">OOS RMSE</th>
                <th className="py-2.5 px-3 text-right">Dir. Accuracy</th>
                <th className="py-2.5 px-3">Method &amp; Source</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#E7EAE6]">
              {data.forecasts.map((f: any) => (
                <tr key={f.ticker}>
                  <td className="py-2.5 px-3">
                    <span className="font-mono font-semibold text-[#030403]">{f.ticker}</span>
                    <span className="block text-[11px] text-[#575B53]">{f.asset_name}</span>
                  </td>
                  <td className="py-2.5 px-3 text-right font-mono">${f.historical_price.toFixed(2)}</td>
                  <td className="py-2.5 px-3 text-right font-mono font-semibold">${f.predicted_price.toFixed(2)}</td>
                  <td className="py-2.5 px-3 text-right font-mono text-[#575B53]">
                    ${f.lower_bound_price.toFixed(2)} – ${f.upper_bound_price.toFixed(2)}
                  </td>
                  <td
                    className={`py-2.5 px-3 text-right font-semibold ${
                      f.expected_return_pct >= 0 ? "text-[#1E6B07]" : "text-red-600"
                    }`}
                  >
                    {f.expected_return_pct >= 0 ? "+" : ""}
                    {f.expected_return_pct}%
                  </td>
                  <td className="py-2.5 px-3 text-right font-mono">{f.rmse_pct}%</td>
                  <td className="py-2.5 px-3 text-right font-mono">{f.directional_accuracy_pct}%</td>
                  <td className="py-2.5 px-3 text-[11px] text-[#575B53]">
                    {f.data_source}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Historical Asset Universe Table */}
      <div className="wp-card p-6 overflow-x-auto">
        <h3 className="text-base font-bold mb-3">Synthetic Asset Universe (Historical Observations)</h3>
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-[#E7EAE6] text-xs text-[#575B53] uppercase">
              <th className="py-2.5 px-3">Ticker</th>
              <th className="py-2.5 px-3">Name</th>
              <th className="py-2.5 px-3">Category</th>
              <th className="py-2.5 px-3 text-right">Latest Price</th>
              <th className="py-2.5 px-3 text-right">2Y Return</th>
              <th className="py-2.5 px-3 text-right">Exp. Annual</th>
              <th className="py-2.5 px-3 text-right">Volatility</th>
              <th className="py-2.5 px-3 text-right">Liquidity</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#E7EAE6]">
            {data.assets.map((a: any) => (
              <tr key={a.ticker}>
                <td className="py-2.5 px-3 font-mono font-semibold">{a.ticker}</td>
                <td className="py-2.5 px-3">{a.name}</td>
                <td className="py-2.5 px-3 text-xs uppercase text-[#575B53]">
                  {a.category}
                </td>
                <td className="py-2.5 px-3 text-right">${a.latest_price.toFixed(2)}</td>
                <td
                  className={`py-2.5 px-3 text-right font-semibold ${
                    a.two_year_return_pct >= 0 ? "text-[#1E6B07]" : "text-red-600"
                  }`}
                >
                  {a.two_year_return_pct >= 0 ? "+" : ""}
                  {a.two_year_return_pct}%
                </td>
                <td className="py-2.5 px-3 text-right">
                  {a.expected_annual_return_pct}%
                </td>
                <td className="py-2.5 px-3 text-right">{a.annual_volatility_pct}%</td>
                <td className="py-2.5 px-3 text-right">
                  {(a.liquidity_score * 100).toFixed(0)}%
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
