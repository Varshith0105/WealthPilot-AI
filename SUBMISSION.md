<div align="center">

# **Problem 5 – Autonomous Portfolio Management System**

</div>

> ### **`Candidate Name:`** **Varshith Julakanti**
> ### **`Institution & Roll Identifier:`** **VIT-AP | 23BCE8221**
> ### **`GitHub Repository Link:`** **https://github.com/Varshith0105/WealthPilot-AI**
> ### **`Target Commit Hash:`** `1b2b12d` *(update if you push a newer final commit)*

---

## 1. Problem Definition

Managing money for 50 clients at once is tricky because every client has their own rules—how much risk they can take, how much cash to keep free, and which assets are banned. If AI agents suggest trades over a 2-year market period, the main risk is that an agent might propose an unsuitable trade during sudden market drops. The goal is to build an autonomous multi-agent system that manages all 50 accounts over 24 months with **zero compliance breaches or unsuitable trades**.

---

## 2. Solution Approach with Use Case

From a portfolio manager's view, the flow is straightforward:
1. Open the dashboard and pick any client (e.g., `WP-C001`, a conservative client banned from buying `CORP_HY`).
2. Run the 6-agent LangGraph workflow or launch a 24-month simulation across 8 market scenarios (`normal`, `bull`, `bear`, `high_volatility`, `rate_shock`, `credit_deterioration`, `liquidity_stress`, `correlated_decline`).
3. The agents profile the client, check market conditions, compute target weights, filter risky buys, and send trades to the compliance gate.
4. Only approved trades update cash and holdings; rejected trades are blocked and logged.

**Trade-off:** Instead of letting an LLM approve trades, I placed a deterministic Python compliance gate (`validate_trade`) before the database so AI mistakes can never break client rules.

---

## 3. User Interface Design

I built an 11-view React + TypeScript dashboard (`Overview`, `Clients`, `Portfolios`, `AI Agents`, `Market Intelligence`, `Risk Management`, `Compliance Center`, `Simulation Lab`, `Transactions`, `Reports`, `Profile Settings`). Users can inspect holdings, test invalid trades live, watch 6-agent traces, compare 21-day forecasts, and run 24-month simulations with dynamic charts.

---

## 4. System Architecture & Technical Approach

- **Orchestration (`LangGraph`)**: A stateful `StateGraph` (`src/wealthpilot/agents/graph.py`) runs six agents in sequence: `ClientProfilingAgent` → `MarketIntelligenceAgent` → `PortfolioOptimizationAgent` → `RiskManagementAgent` → `ComplianceAgent` → `PortfolioMonitoringAgent`.
- **Market & Forecasting**: Uses 504 days of correlated Geometric Brownian Motion prices across 8 assets, `KMeans(n_clusters=3)` for market regime detection, and `Ridge(alpha=10.0)` regression for 21-day forward projections with out-of-sample RMSE and 95% empirical intervals.
- **Portfolio Math (`CVXPY`)**: Maximizes $\mu^\top w - \lambda w^\top \Sigma w$ subject to $\sum w = 1$, $w \ge 0$, single-asset caps, equity ceilings, liquidity floors, and $w^\top \Sigma w \le \sigma_{\max}^2$. If the primary solver (`OSQP`/`SCS`) is infeasible, it falls back to minimum-variance, then safe liquid allocation.

---

## 5. Invariants, Concurrency & Edge Conditions

The compliance gate (`src/wealthpilot/compliance/engine.py`) and ledger (`src/wealthpilot/execution/ledger.py`) guarantee 10 hard rules:
1. Client isolation (one client never touches another's portfolio).
2. Valid `BUY`/`SELL` side and positive finite quantity.
3. Idempotency keys block duplicate trade submissions.
4. Prohibited assets and disallowed categories are rejected.
5. Cash sufficiency on `BUY`; holdings sufficiency on `SELL`.
6. Post-trade single-asset, equity-exposure, liquidity-floor, and volatility-ceiling limits.
7. Per-client `threading.Lock`, SQLAlchemy rollback on error, and SHA-256 hash-chained `audit_logs`.

Tested edge cases include prohibited `CORP_HY` buys, negative quantities, concurrent `ThreadPoolExecutor` submissions, and duplicate idempotency keys.

---

## 6. Empirical Benchmarks & Performance Metrics

Measured locally on Python 3.11 + SQLite WAL (`python -m wealthpilot.monitoring.benchmarks`, `seed=99`, `normal`, `24` months, `50` clients):
- **Retrieve 50 clients**: `p50 = 0.50 ms`, `p95 = 1.06 ms`, `p99 = 1.92 ms`
- **CVXPY optimization**: `p50 = 14.87 ms`, `p95 = 21.67 ms`
- **Compliance check**: `p50 = 1.87 ms`, `p95 = 3.69 ms`
- **Full 6-agent workflow**: `p50 = 196.12 ms`, `p95 = 351.44 ms`
- **24-month 50-client simulation**: `28.17 s` total (`2,614` trades executed, `1,544` rejected, `0` compliance breaches)

---

## 7. Trade-Off Analysis & Scalability Limits

- **Trade-off**: Used deterministic math/ML (`CVXPY`, `KMeans`, `Ridge`) by default instead of external LLM APIs so runs are fast, reproducible, and work offline with zero API keys.
- **10x Bottleneck**: At 500 clients (`10x`), per-client in-process `threading.Lock` and SQLite's single-writer lock would bottleneck concurrent writes.
- **Remediation**: Switch to PostgreSQL (`docker-compose.yml` already includes `postgres:16-alpine`), use row-level `SELECT ... FOR UPDATE` locks, and cache covariance/optimization matrices in Redis.

---

## 8. AI Assistance Audit Log (Mandatory)

- **Tools Used**: Gemini / Antigravity coding assistant for scaffolding, testing, and documentation review.
- **Real AI Bug Caught & Fixed**: During stress testing, the AI-generated `MarketIntelligenceAgent` silently fell back to `"normal"` database prices whenever a stress scenario (like `bear`) had no rows in `market_prices`, which meant stress tests were actually running on normal data. I diagnosed this by tracing `node_market_intelligence`, fixed it to generate scenario-specific correlated series via `generate_correlated_market_series(scenario=scen)`, and added automated tests across all 8 scenarios in `tests/test_agents_and_forecasting.py`.
