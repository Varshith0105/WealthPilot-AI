# Problem 5 – WealthPilot AI Autonomous Portfolio Management System

**Candidate Name:** Varshith Julakanti  
**Institution:** VIT-AP University | 23BCE8221  
**GitHub Repository:** https://github.com/Varshith0105/WealthPilot-AI  
**Target Implementation Commit:** `25c0504ef868040a4579a1852b00cc64006d5ecd`

---

## 1. Problem Definition

Managing money for 50 clients at once is tricky because every client has their own rules—how much risk they can take, how much cash to keep free, and which assets are banned. When AI agents rebalance portfolios over a 2-year horizon, the main danger is that an agent might propose an unsuitable trade during sudden market drops. The goal is to build an autonomous multi-agent system that manages all 50 accounts over 24 months with **zero compliance breaches or unsuitable trades**.

---

## 2. Solution Approach with Use Case

From a portfolio manager's view, the flow is simple:
1. Open the dashboard and pick any client (e.g., `WP-C001`, a conservative client banned from buying `CORP_HY`).
2. Run the 6-agent LangGraph workflow or launch a 24-month simulation across 8 scenarios (`normal`, `bull`, `bear`, `high_volatility`, `rate_shock`, `credit_deterioration`, `liquidity_stress`, `correlated_decline`).
3. The agents profile the client, analyze market conditions, compute target weights, filter risky buys, and send trades to the compliance gate.
4. Only approved trades update cash and holdings; rejected trades are blocked and logged in the audit trail.

**Trade-off:** Instead of letting an LLM approve trades, I placed a deterministic Python compliance gate (`validate_trade`) before the database so AI mistakes can never break client rules.

---

## 3. User Interface Design

I built an 11-view React + TypeScript dashboard (`Overview`, `Clients`, `Portfolios`, `AI Agents`, `Market Intelligence`, `Risk Management`, `Compliance Center`, `Simulation Lab`, `Transactions`, `Reports`, `Profile Settings`). Users can inspect holdings, test bad trades live, view 6-agent traces, compare 21-day forecasts, and run 24-month simulations showing executed and rejected trades dynamically.

---

## 4. System Architecture & Technical Approach

- **Orchestration (`LangGraph`)**: A stateful `StateGraph` (`src/wealthpilot/agents/graph.py`) runs six agents in sequence: `ClientProfilingAgent` → `MarketIntelligenceAgent` → `PortfolioOptimizationAgent` → `RiskManagementAgent` → `ComplianceAgent` → `PortfolioMonitoringAgent`.
- **Market & Forecasting**: Uses 504 days of correlated Geometric Brownian Motion prices across 8 assets, `KMeans(n_clusters=3)` for regime detection, and `Ridge(alpha=10.0)` regression for 21-day forward projections with out-of-sample RMSE and 95% empirical intervals.
- **Portfolio Math (`SciPy SLSQP` + `CVXPY`)**: Maximizes $\mu^\top w - \lambda w^\top \Sigma w$ subject to $\sum w = 1$, $w \ge 0$, single-asset caps, equity ceilings, liquidity floors, and $w^\top \Sigma w \le \sigma_{\max}^2$. Uses a fast `SLSQP` path (~1 ms) with strict constraint checks and automatic `CVXPY` (`OSQP`/`SCS`) + minimum-variance fallbacks.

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

Tested edge cases (`23/23` pytest tests passing) include prohibited `CORP_HY` buys, negative quantities, concurrent `ThreadPoolExecutor` submissions, duplicate idempotency keys, and user profile isolation.

---

## 6. Empirical Benchmarks & Performance Metrics

Measured locally on Python 3.11 + SQLite WAL after optimization:
- **Retrieve 50 clients**: `p50 = 1.15 ms`, `p95 = 2.57 ms`, `p99 = 4.17 ms`
- **Portfolio optimization (`SLSQP` + `CVXPY`)**: `p50 = 13.64 ms`, `p95 = 23.00 ms`
- **Compliance validation**: `p50 = 4.03 ms`, `p95 = 5.95 ms`
- **Full 6-agent LangGraph workflow**: `p50 = 422.39 ms`, `p95 = 772.87 ms`
- **24-month 50-client simulation**: **`4.58 s`** on a clean DB (`seed=42`, `normal`: `2,642` executed, `1,517` rejected, `0` breaches) and **`6.07 s`** via `benchmarks.py` (`seed=99`, `normal`: `2,371` executed, `1,595` rejected, `0` breaches)—a **~12× speedup** from `55.89 s` locally (`162.5 s` on Render).

---

## 7. Trade-Off Analysis & Scalability Limits

- **Trade-off**: Used deterministic math/ML (`SLSQP`/`CVXPY`, `KMeans`, `Ridge`) and SQLAlchemy Core bulk inserts (`insert(...)`) in batch simulations instead of external LLM APIs or per-row ORM flushes.
- **10× Bottleneck**: At 500 clients (`10×`), in-process `threading.Lock` and SQLite's single-writer lock would bottleneck concurrent API writes.
- **Remediation**: Switch to PostgreSQL (`docker-compose.yml` includes `postgres:16-alpine`), use row-level `SELECT ... FOR UPDATE` locks, and cache covariance matrices in Redis.

---

## 8. AI Assistance Audit Log (Mandatory)

- **Tools Used**: Gemini / Antigravity coding assistant for scaffolding, profiling, testing, and documentation review.
- **Real AI Bug Caught & Fixed**: During stress testing, `MarketIntelligenceAgent` silently fell back to `"normal"` database prices whenever a stress scenario (like `bear`) had no rows in `market_prices`, causing stress runs to evaluate normal data. I diagnosed this in `node_market_intelligence`, fixed it to generate scenario-specific correlated series via `generate_correlated_market_series(scenario=scen)`, and added tests across all 8 scenarios in `tests/test_agents_and_forecasting.py`.
