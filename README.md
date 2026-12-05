# WealthPilot AI

**Autonomous Multi Agent Portfolio Management, Quantitative Optimization & Deterministic Compliance Platform**

*Safety-first autonomous wealth management across 50 isolated client mandates with LangGraph orchestration, CVXPY optimization, Ridge forecasting, and a deterministic execution gate.*

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-030403?style=flat-square&logo=python&logoColor=white)](pyproject.toml)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-030403?style=flat-square&logo=fastapi&logoColor=5BD62A)](src/wealthpilot/main.py)
[![React 18](https://img.shields.io/badge/React-18.3-030403?style=flat-square&logo=react&logoColor=5BD62A)](frontend/package.json)
[![LangGraph](https://img.shields.io/badge/LangGraph-0.2.55-030403?style=flat-square)](src/wealthpilot/agents/graph.py)
[![CI](https://img.shields.io/badge/CI-GitHub%20Actions-5BD62A?style=flat-square&logo=githubactions&logoColor=030403)](.github/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-5BD62A?style=flat-square)](LICENSE)

> **Synthetic Data Notice:** All client accounts, market prices, portfolio valuations, forecasts, and simulation outputs in WealthPilot AI are deterministic synthetic simulations generated for engineering demonstration and testing—not live exchange feeds or regulated investment advice.

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Problem Statement](#2-problem-statement)
3. [Solution Overview](#3-solution-overview)
4. [Key Features](#4-key-features)
5. [System Architecture](#5-system-architecture)
6. [Multi-Agent Architecture](#6-multi-agent-architecture)
7. [LangGraph Workflow](#7-langgraph-workflow)
8. [Financial Optimization Engine](#8-financial-optimization-engine)
9. [Risk Management Architecture](#9-risk-management-architecture)
10. [Compliance and Execution Safety](#10-compliance-and-execution-safety)
11. [Database Architecture](#11-database-architecture)
12. [Market Intelligence and Forecasting](#12-market-intelligence-and-forecasting)
13. [Simulation Engine](#13-simulation-engine)
14. [Technology Stack](#14-technology-stack)
15. [Repository Structure](#15-repository-structure)
16. [Installation and Local Setup](#16-installation-and-local-setup)
17. [Docker Deployment](#17-docker-deployment)
18. [API Documentation](#18-api-documentation)
19. [Dashboard Documentation](#19-dashboard-documentation)
20. [Testing and Quality Assurance](#20-testing-and-quality-assurance)
21. [Security and Reliability](#21-security-and-reliability)
22. [Known Limitations](#22-known-limitations)
23. [Roadmap](#23-roadmap)
24. [Contributing](#24-contributing)
25. [License](#25-license)
26. [Disclaimer](#26-disclaimer)

---

## 1. Executive Summary

**WealthPilot AI** is an end-to-end simulated autonomous portfolio management platform engineered to manage **50 isolated synthetic client accounts** across Conservative, Moderate, and Aggressive mandates. Six specialized agents orchestrated by **LangGraph** analyze synthetic market regimes, solve constrained mean-variance optimization problems via **CVXPY**, evaluate portfolio risk, and propose rebalancing trades.

Crucially, **upstream AI and optimization outputs are untrusted proposals**. Every trade must pass an independent, deterministic Python **Compliance & Execution Gate** enforcing cash sufficiency, holdings sufficiency, prohibited assets, single-asset concentration, equity exposure ceilings, liquidity floors, volatility limits, idempotency, and SHA-256 hash-chained audit logging before any database state is mutated.

### Quick Start (60 Seconds)

```powershell
# Terminal 1 — Start FastAPI Backend (port 8000)
.\.venv\Scripts\uvicorn.exe wealthpilot.main:app --reload --port 8000

# Terminal 2 — Start React + Vite Dashboard (port 5173)
cd frontend; npm.cmd run dev
```

Open **http://localhost:5173** for the dashboard or **http://localhost:8000/docs** for interactive Swagger API docs.

---

## 2. Problem Statement

Traditional portfolio operations face recurring engineering and governance bottlenecks:

| Challenge | How WealthPilot AI Addresses It |
|---|---|
| **Fragmented financial data** | Normalizes clients, mandates, assets, prices, holdings, and trades in a single relational schema (`src/wealthpilot/models/orm.py`). |
| **Manual monitoring & portfolio drift** | `PortfolioMonitoringAgent` and `SimulationEngine` detect allocation drift (`>= 5%`) against target weights and emit rebalancing trades. |
| **Risk exposure & regime shifts** | KMeans regime classification (`NORMAL`, `BULL`, `BEAR`, `HIGH_VOLATILITY`) and deterministic risk checks block risk-increasing buys when ceilings are breached. |
| **Client-specific restrictions** | Per-client `ClientConstraint` records enforce prohibited assets (e.g., `CORP_HY`), equity ceilings, and liquidity floors. |
| **Policy compliance & auditability** | Deterministic `validate_trade` gate + atomic `execute_trade_with_gate` + SHA-256 `AuditLog` chain provide full decision traceability. |

---

## 3. Solution Overview

| Capability | Description | Responsible Module | Verification Status |
|---|---|---|---|
| **6-Agent Orchestration** | Stateful LangGraph pipeline with persisted execution traces | `src/wealthpilot/agents/graph.py` | Verified via `pytest` & live API |
| **Constrained Optimization** | CVXPY mean-variance optimization with min-var & liquid fallbacks | `src/wealthpilot/finance/optimizer.py` | Verified via `pytest` |
| **Deterministic Compliance Gate** | 10-point safety validation before any trade commit | `src/wealthpilot/compliance/engine.py` | Verified via adversarial `pytest` |
| **Atomic Execution Ledger** | Per-client locking, idempotency keys, rollback, SHA-256 audit chain | `src/wealthpilot/execution/ledger.py` | Verified via concurrency `pytest` |
| **24M Multi-Scenario Simulation** | Seeded simulation across 8 stress scenarios & 50 clients | `src/wealthpilot/simulation/engine.py` | Verified via `pytest` & Chrome UI |
| **Statistical Forecasting** | Ridge regression 21D forward projections with OOS RMSE & 95% CI | `src/wealthpilot/finance/forecasting.py` | Verified via `pytest` & Chrome UI |
| **Global User Profile** | Persistent `UserProfile` (`GET/PUT /api/profile`) synced across UI | `src/wealthpilot/api/routes.py`, `ProfileContext.tsx` | Verified via `pytest` & `tsc`/`vite` |

---

## 4. Key Features

- **50 Isolated Synthetic Client Mandates**: 18 Conservative, 20 Moderate, and 12 Aggressive accounts (`WP-C001`–`WP-C050`).
- **6-Agent LangGraph Workflow**: Sequential stateful execution with per-node timing, input/output summaries, and error persistence.
- **Deterministic Financial Mathematics**: Daily/monthly returns, annualized expected returns, PSD-regularized covariance, Sharpe ratio, max drawdown, and basis-point transaction costs.
- **KMeans Regime Classification & Ridge Forecasting**: Scikit-learn KMeans regime detection and Ridge regression 21-day projections with empirical 95% intervals.
- **Independent Compliance Gate**: Rejects prohibited, underfunded, over-concentrated, or duplicate trades while leaving portfolio state untouched.
- **11-View React Fintech Dashboard**: Dynamic Recharts visualizations, interactive Compliance Test Console, Simulation Lab, and Global Profile Settings.

---

## 5. System Architecture

![WealthPilot AI System Architecture](docs/architecture/diagrams/system-architecture.png)

[Open System Architecture Draw.io XML](docs/architecture/diagrams/system-architecture.drawio) | [Scalable SVG](docs/architecture/diagrams/system-architecture.svg) | [Detailed System Architecture Doc](docs/architecture/system-architecture.md)

**How the System Fits Together:**
- **Top Layer (UI → API → Orchestrator)**: Users interact with the 11-view React dashboard, which sends JSON requests to FastAPI (`/api/*`) to trigger either the 6-agent LangGraph workflow or the 24-month simulation engine.
- **Middle Layer (Quantitative Finance & ML)**: The Optimization Engine (CVXPY), Market & Forecasting module (KMeans + Ridge 21D), 24M Simulation Engine, and Risk Management engine compute target weights and rebalancing trades.
- **Bottom Layer (Safety Gate & Ledger)**: Every proposed trade must pass the **Deterministic Compliance Gate** (10 checks) before the **Atomic Execution Ledger** updates balances, records approvals/rejections, and appends to the SHA-256 hash-chained database.

---

## 6. Multi-Agent Architecture

![WealthPilot AI Agent Workflow](docs/architecture/diagrams/agent-workflow.png)

[Open Agent Workflow Draw.io XML](docs/architecture/diagrams/agent-workflow.drawio) | [Scalable SVG](docs/architecture/diagrams/agent-workflow.svg) | [Detailed Agent Architecture Doc](docs/architecture/agent-architecture.md)

**Reading the Workflow:**
- **Happy Path**: A client request flows through `ClientProfilingAgent` → `MarketIntelligenceAgent` → `PortfolioOptimizationAgent` → `RiskManagementAgent` → `ComplianceAgent` → `Atomic Trade Execution` → `PortfolioMonitoringAgent`.
- **Fail-Safe Paths**: If a client is not found, `ClientProfilingAgent` persists a `FAILED` log and halts immediately. If `ComplianceAgent` rejects a trade, portfolio holdings remain untouched and a `ComplianceEvent` + `AuditLog` entry are recorded before `PortfolioMonitoringAgent` finalizes the run.

1. **Client Profiling Agent (`ClientProfilingAgent`)**: Queries `Client`, `ClientConstraint`, and `Portfolio` for `client_id`. If missing, persists a `FAILED` `AgentExecution` record, commits, and halts downstream nodes.
2. **Market Intelligence Agent (`MarketIntelligenceAgent`)**: Loads `MarketPrice` rows for the requested `scenario` (or generates deterministic correlated series for stress scenarios), computes returns, PSD covariance, KMeans regime, and Ridge 21D forecasts.
3. **Portfolio Optimization Agent (`PortfolioOptimizationAgent`)**: Runs CVXPY mean-variance optimization (`optimize_portfolio`) and generates ordered rebalancing trades (`SELL` before `BUY`).
4. **Risk Management Agent (`RiskManagementAgent`)**: Evaluates target volatility, Sharpe, current max drawdown, single-asset concentration, equity exposure, and liquidity floor. Blocks `BUY` trades if risk ceilings are breached.
5. **Compliance Agent (`ComplianceAgent`)**: Independently validates every `risk_approved_trade` through `validate_trade` or `execute_trade_with_gate`.
6. **Portfolio Monitoring Agent (`PortfolioMonitoringAgent`)**: Queries persisted `Portfolio`, `PortfolioHolding`, and `Trade` records to compute actual NAV, allocation drift (`>= 5%`), and client trade counts, committing the final `AuditLog` entry.

---

## 7. LangGraph Workflow

`run_multi_agent_workflow` (`src/wealthpilot/agents/graph.py`) compiles a LangGraph `StateGraph(WorkflowState)` with linear edges from `client_profiling` → `market_intelligence` → `portfolio_optimization` → `risk_management` → `compliance_execution` → `portfolio_monitoring` → `END`.

- Every node checks `if state.get("error"): return state` so failed runs never fabricate downstream results.
- Every node appends a structured trace (`agent_name`, `status`, `task`, `input_summary`, `output_summary`, `duration_ms`, `error_details`, `next_node`) to `state["agent_logs"]` and persists an `AgentExecution` row.

---

## 8. Financial Optimization Engine

Implemented in `src/wealthpilot/finance/optimizer.py` using **CVXPY** (`OSQP` primary solver, `SCS` fallback):

- **Objective**: Maximize $\mu^\top w - \lambda w^\top \Sigma w$, where $\mu$ is the annualized expected return vector, $\Sigma$ is the PSD-regularized covariance matrix, $w$ is the asset weight vector, and $\lambda$ is risk aversion (`6.0` conservative, `3.0` moderate, `1.2` aggressive).
- **Constraints**:
  - $\sum w_i = 1.0$, $w_i \ge 0$ (no short selling)
  - $w_i \le \text{max\_single\_asset\_pct}$
  - $w_i = 0$ for prohibited assets or disallowed categories
  - $\sum_{i \in \text{equity}} w_i \le \text{max\_equity\_pct}$
  - $\sum_{i \in \text{liquid}} w_i \ge \text{min\_liquidity\_pct}$
  - $w^\top \Sigma w \le \text{max\_volatility}^2$
- **Fallbacks**: If the primary problem is infeasible or breaches the volatility ceiling, `_minimum_variance_fallback` minimizes $w^\top \Sigma w$ subject to constraints, with an ultimate safe liquid-heavy fallback (`LIQ_MMF`).

---

## 9. Risk Management Architecture

- **Metrics (`src/wealthpilot/finance/metrics.py`)**: Portfolio volatility $\sqrt{w^\top \Sigma w}$, Sharpe ratio `(return - 0.03) / volatility`, and peak-to-trough `max_drawdown`.
- **Agent Risk Filtering**: `RiskManagementAgent` inspects concentration, equity exposure, liquidity ratio, and volatility utilization (`> 90%` warning; `> ceiling` blocks `BUY` trades while allowing risk-reducing `SELL`s).
- **Risk Overview API (`GET /api/risk/overview`)**: Aggregates portfolio volatility, Sharpe, drawdown, cash liquidity vs. minimum floor, and threshold proximity alerts (`>= 85%` utilization).

---

## 10. Compliance and Execution Safety

`src/wealthpilot/compliance/engine.py` (`validate_trade`) and `src/wealthpilot/execution/ledger.py` (`execute_trade_with_gate`) form the authoritative safety boundary:

- **10 Enforced Checks**: `UNAUTHORIZED_TRADE`, `IDEMPOTENCY_CHECK`, `CLIENT_ISOLATION`, `PROHIBITED_ASSET`, `CASH_SUFFICIENCY`, `HOLDINGS_SUFFICIENCY`, `SINGLE_ASSET_LIMIT`, `EQUITY_EXPOSURE_LIMIT`, `LIQUIDITY_FLOOR`, and `RISK_CEILING`.
- **Zero-Mutation Guarantee on Rejection**: Rejected trades are recorded in `trades` (`status="REJECTED"`), `trade_approvals`, `compliance_events`, and `audit_logs`, while `portfolios` and `portfolio_holdings` remain untouched.
- **Atomicity & Audit Chain**: Per-client `threading.Lock`, SQLAlchemy `db.rollback()` on execution error, and SHA-256 hash-chained `AuditLog` (`payload_hash = sha256(previous_hash | details)`).

---

## 11. Database Architecture

![WealthPilot AI Database ER Diagram](docs/architecture/diagrams/database-er.png)

[Open Database ER Draw.io XML](docs/architecture/diagrams/database-er.drawio) | [Scalable SVG](docs/architecture/diagrams/database-er.svg) | [Detailed Database Architecture Doc](docs/architecture/database-architecture.md)

**Schema Highlights:**
- **Client & Portfolio Core**: `clients` has 1:1 relationships with `client_constraints` and `portfolios`; `portfolios` and `assets` link 1:N to `portfolio_holdings`.
- **Execution & Governance**: `trades` (keyed by `idempotency_key`) links 1:N to `trade_approvals`, while `compliance_events`, `agent_executions`, and hash-chained `audit_logs` capture every decision.
- **Simulations & User Identity**: `simulations` links 1:N to monthly `simulation_results`, and `user_profiles` persists the global dashboard display name.

15 normalized SQLAlchemy 2.0 tables (`src/wealthpilot/models/orm.py`): `clients`, `client_constraints`, `assets`, `market_prices`, `portfolios`, `portfolio_holdings`, `trades`, `trade_approvals`, `compliance_rules`, `compliance_events`, `agent_executions`, `simulations`, `simulation_results`, `audit_logs`, and `user_profiles`.

---

## 12. Market Intelligence and Forecasting

- **Synthetic Market Generator (`generate_correlated_market_series`)**: Generates 504 trading days of correlated Geometric Brownian Motion prices across 8 asset classes using Cholesky decomposition of `BASE_CORRELATION`.
- **Scenarios**: `normal`, `bull`, `bear`, `high_volatility`, `rate_shock`, `credit_deterioration`, `liquidity_stress`, `correlated_decline`.
- **Regime Detection**: Scikit-learn `KMeans(n_clusters=3, random_state=42)` on rolling 21-day return/volatility windows.
- **Forecasting (`src/wealthpilot/finance/forecasting.py`)**: `Ridge(alpha=10.0)` trained on 5D/21D lagged returns and 21D volatility to project 21-day forward prices, evaluated via 75%/25% walk-forward `rmse_pct` and `directional_accuracy_pct` with 95% empirical prediction intervals.

---

## 13. Simulation Engine

`src/wealthpilot/simulation/engine.py` (`run_simulation`) executes deterministic multi-month simulations (`months` 1–36, `num_clients` 1–50, configurable `seed`):
- Marks all client portfolios to market each month (21 trading days/month).
- Re-optimizes target weights per unique constraint signature and triggers rebalancing when `max_drift >= 0.05`.
- Routes every rebalancing trade through `execute_trade_with_gate` and persists monthly `SimulationResult` KPIs.

---

## 14. Technology Stack

| Layer | Technology | Purpose |
|---|---|---|
| **Backend API** | Python 3.11+, FastAPI 0.115.6, Pydantic v2, Uvicorn | REST API, schema validation, OpenAPI docs |
| **Multi-Agent Orchestration** | LangGraph 0.2.55, LangChain Core 0.3.21 | Stateful 6-agent graph orchestration |
| **Quantitative Finance & ML** | NumPy, Pandas, SciPy, CVXPY 1.5.3, PyPortfolioOpt, scikit-learn | Optimization, covariance, KMeans, Ridge forecasting |
| **Persistence** | SQLAlchemy 2.0.36, PostgreSQL 16 (psycopg2), SQLite WAL | Relational storage and ACID transactions |
| **Frontend UI** | React 18.3, TypeScript 5.6, Vite 6.0, Tailwind CSS 3.4, Recharts 2.15, Lucide | 11-view fintech dashboard & dynamic charts |
| **Testing** | Pytest 8.3, Hypothesis 6.122, HTTPX 0.28 | Unit, property-based, compliance, concurrency, API tests |

---

## 15. Repository Structure

```text
wealthpilot-AI/
├── .github/
│   ├── workflows/ci.yml              # GitHub Actions CI (pytest + vite build)
│   ├── ISSUE_TEMPLATE/               # Bug report & feature request templates
│   └── PULL_REQUEST_TEMPLATE.md
├── docs/
│   ├── api/api-reference.md          # Complete REST API reference
│   ├── architecture/                 # System, agent, DB, deployment, security docs
│   │   └── diagrams/                 # .png, .svg, and .drawio XML diagrams
│   └── development/testing.md        # Test suite & verification guide
├── frontend/
│   ├── src/
│   │   ├── components/               # KpiCard, StatusBadge
│   │   ├── context/                  # ProfileContext (global user profile state)
│   │   ├── layouts/                  # DashboardLayout (sidebar, topbar, dropdown)
│   │   ├── pages/                    # 11 dashboard views
│   │   ├── services/api.ts           # Typed fetch client + 422 error parser
│   │   └── types/api.ts              # TypeScript interfaces
│   ├── Dockerfile                    # Nginx production container
│   ├── package.json
│   └── vite.config.ts
├── src/wealthpilot/
│   ├── agents/graph.py               # LangGraph 6-agent orchestrator
│   ├── api/routes.py                 # FastAPI /api/* endpoints
│   ├── compliance/engine.py          # Deterministic 10-check compliance gate
│   ├── database/                     # Session management & deterministic seeding
│   ├── execution/ledger.py           # Atomic execution, locks, SHA-256 audit log
│   ├── finance/                      # Metrics, CVXPY optimizer, Ridge forecasting
│   ├── models/                       # SQLAlchemy ORM & Pydantic v2 schemas
│   ├── monitoring/benchmarks.py      # Empirical latency benchmark suite
│   ├── simulation/engine.py          # 24M multi-scenario simulation engine
│   ├── config.py                     # Pydantic settings
│   └── main.py                       # FastAPI app entrypoint & lifespan seeding
├── tests/                            # 5 test modules (23 automated tests)
├── .dockerignore
├── .env.example
├── .gitignore
├── AI_ASSISTANCE_LOG.md
├── CHANGELOG.md
├── CODE_OF_CONDUCT.md
├── CONTRIBUTING.md
├── Dockerfile
├── LICENSE                           # MIT License (Varshith Julakanti)
├── Makefile
├── README.md
├── SECURITY.md
├── SUBMISSION.md
├── docker-compose.yml
└── pyproject.toml
```

---

## 16. Installation and Local Setup

### Prerequisites
- Python `3.11+`
- Node.js `20+` and `npm`

### Windows PowerShell
```powershell
git clone <repository-url>
cd wealthpilot-AI
Copy-Item .env.example .env

# Backend setup
python -m venv .venv
.\.venv\Scripts\pip.exe install -e ".[dev]"
.\.venv\Scripts\uvicorn.exe wealthpilot.main:app --reload --port 8000

# Frontend setup (new terminal)
cd frontend
npm.cmd install
npm.cmd run dev
```

### Linux / macOS
```bash
git clone <repository-url>
cd wealthpilot-AI
cp .env.example .env

python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn wealthpilot.main:app --reload --port 8000

# Frontend setup (new terminal)
cd frontend && npm install && npm run dev
```

- **Frontend Dashboard**: `http://localhost:5173`
- **Backend API & Swagger Docs**: `http://localhost:8000/docs`

---

## 17. Docker Deployment

![WealthPilot AI Deployment Architecture](docs/architecture/diagrams/deployment-architecture.png)

[Open Deployment Draw.io XML](docs/architecture/diagrams/deployment-architecture.drawio) | [Scalable SVG](docs/architecture/diagrams/deployment-architecture.svg) | [Detailed Deployment Doc](docs/architecture/deployment-architecture.md)

`docker-compose.yml` defines three services: `postgres` (`5432`), `backend` (`8000`, healthcheck `/api/health`), and `frontend` (`3000:80`).

```bash
docker compose up --build      # Start all services
docker compose logs -f         # Tail logs
docker compose down -v         # Stop and remove volumes
```

> **Verification Note**: Docker configuration files were audited, but live `docker compose up --build` execution was not tested in this host environment because the Docker Desktop daemon was not running.

---

## 18. API Documentation

See [docs/api/api-reference.md](docs/api/api-reference.md) for full request/response examples and schemas.

| Method | Endpoint | Description | Auth | Response |
|---|---|---|---|---|
| `GET` | `/api/health` | System health & seeded counts | None | `HealthResponse` |
| `GET` | `/api/dashboard/summary` | Aggregate AUM, allocation, performance, agents | None | `DashboardSummaryOut` |
| `GET` | `/api/clients` | Paginated client directory | None | `PaginatedClientsOut` |
| `GET` | `/api/clients/{client_id}` | Client constraints & holdings | None | `ClientDetailOut` |
| `GET` | `/api/portfolios` | List client portfolios | None | `List[PortfolioOut]` |
| `GET` | `/api/portfolios/{client_id}` | Portfolio NAV, holdings & target allocation | None | `PortfolioOut` |
| `GET` | `/api/agents/status` | Recent LangGraph agent executions | None | `List[AgentExecutionOut]` |
| `POST` | `/api/agents/run` | Trigger 6-agent workflow | None | Workflow JSON |
| `GET` | `/api/market/overview` | Asset metrics, KMeans regime, 21D forecasts | None | Market JSON |
| `GET` | `/api/risk/overview` | Volatility, Sharpe, drawdown, alerts | None | Risk JSON |
| `GET` | `/api/compliance/summary` | Validation stats & rules | None | Compliance JSON |
| `POST` | `/api/compliance/validate` | Deterministic trade validation / execution | None | `TradeValidationResponse` |
| `GET` | `/api/compliance/audit-logs` | Hash-chained audit log entries | None | `List[AuditLogOut]` |
| `GET` | `/api/transactions` | Executed & rejected trades ledger | None | `List[TradeOut]` |
| `POST` | `/api/simulation/run` | Run multi-month scenario simulation | None | `SimulationOut` |
| `GET` | `/api/simulations` | List simulation runs | None | `List[SimulationOut]` |
| `GET` | `/api/simulation/{simulation_id}` | Simulation summary | None | `SimulationOut` |
| `GET` | `/api/simulation/{simulation_id}/results` | Monthly simulation results | None | `List[SimulationMonthOut]` |
| `GET` | `/api/reports/performance` | Profile performance & simulation summaries | None | Report JSON |
| `GET` | `/api/reports/compliance` | Compliance & audit counts | None | Report JSON |
| `GET` | `/api/profile` | Get persistent user display profile | `X-User-Key` (optional) | `UserProfileOut` |
| `PUT` | `/api/profile` | Update persistent user display name | `X-User-Key` (optional) | `UserProfileOut` |

---

## 19. Dashboard Documentation

All 11 views live under `frontend/src/pages/`:
- **Overview** (`OverviewPage.tsx`): 5 KPI cards, Performance Overview (`1M`/`3M`/`6M`/`1Y`/`2Y`), Asset Allocation donut, Client Directory, Agent Activity, Compliance & Audit.
- **Clients** (`ClientsPage.tsx`): Searchable/filterable 50-client table and mandate detail modal.
- **Portfolios** (`PortfoliosPage.tsx`): Actual vs. Target vs. Comparison client `BarChart` and holdings table.
- **AI Agents** (`AgentsPage.tsx`): 6-stage LangGraph pipeline trigger (8 scenarios) and full execution trace table.
- **Market Intelligence** (`MarketPage.tsx`): 8-asset price trajectories, rolling 21D volatility trends, KMeans regime badge, and 21D Ridge forecast table.
- **Risk Management** (`RiskPage.tsx`): Volatility vs. ceiling chart, liquidity buffer chart, proximity alerts, and utilization table.
- **Compliance Center** (`CompliancePage.tsx`): Interactive Compliance Gate Test Console with valid/adversarial presets and audit logs.
- **Simulation Lab** (`SimulationPage.tsx`): Multi-scenario controls (`1–36` months, `1–50` clients, seed), AUM/trades/risk charts, JSON report download.
- **Transactions & Audit** (`TransactionsPage.tsx`): Filterable ledger (`ALL`/`EXECUTED`/`REJECTED`) with CSV export.
- **Reports** (`ReportsPage.tsx`): Risk profile return vs. volatility chart, compliance summary, and recent simulation summaries.
- **Profile Settings** (`ProfileSettingsPage.tsx`): Global user display name editor with live avatar initials synced across sidebar, topbar, and greetings.

---

## 20. Testing and Quality Assurance

```powershell
# Backend test suite (23 tests across 5 modules)
.\.venv\Scripts\pytest.exe tests/

# Frontend TypeScript & Vite production build
cd frontend
npm.cmd run build
```

- **Automated Backend Tests**: Verified `19/19` passing on the core/agent/forecasting/API suite and `4/4` passing on `tests/test_profile.py`.
- **Frontend Build**: Verified `tsc -b && vite build` succeeds with zero TypeScript errors.
- **Detailed Guide**: See [docs/development/testing.md](docs/development/testing.md).

---

## 21. Security and Reliability

See [SECURITY.md](SECURITY.md) and [docs/architecture/security-architecture.md](docs/architecture/security-architecture.md) for trust boundaries, deterministic gate guarantees, SHA-256 audit chaining, and vulnerability reporting.

---

## 22. Known Limitations

- Market data and 21-day Ridge forecasts are derived from synthetic correlated GBM series, not live exchange feeds.
- Client/portfolio/simulation endpoints do not enforce user authentication; `/api/profile` uses an optional `X-User-Key` header.
- Per-client execution locking uses in-process `threading.Lock`; multi-worker deployments require PostgreSQL `SELECT ... FOR UPDATE` or distributed locks.
- Docker Compose container runtime was not verified in this host session.

---

## 23. Roadmap

- **Completed**: 50 synthetic mandates, CVXPY optimizer, 10-check compliance gate, SHA-256 audit chain, 6-agent LangGraph workflow, Ridge forecasting, 24M simulation engine, 11-view React dashboard, global persistent user profile.
- **In Progress**: Full end-to-end Docker Compose runtime verification.
- **Planned**: JWT/OAuth2 authentication, Alembic migration scripts, distributed Redis/PostgreSQL row locks for multi-worker scaling.

---

## 24. Contributing

Contributions are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) before submitting a pull request.

---

## 25. License

This project is licensed under the **MIT License** — see [LICENSE](LICENSE) for full terms. Copyright (c) 2026 Varshith Julakanti.

---

## 26. Disclaimer

WealthPilot AI is an engineering, simulation, and software architecture demonstration project. It is **not** a licensed investment advisory service, broker-dealer, or regulated financial execution system, and must not be used for real-world capital allocation or financial advice.
