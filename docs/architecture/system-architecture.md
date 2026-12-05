# System Architecture

![WealthPilot AI System Architecture](diagrams/system-architecture.png)

[Open Editable Draw.io Diagram](diagrams/system-architecture.drawio) | [View Scalable SVG](diagrams/system-architecture.svg)

WealthPilot AI is organized as a layered, deterministic-first autonomous portfolio management platform. Upstream AI and quantitative optimization layers propose allocations and rebalancing trades, while an independent deterministic compliance gate and atomic execution ledger control all state mutations.

---

## Architectural Layers

1. **Presentation Layer (`frontend/src/`)**
   - React 18 + TypeScript + Vite single-page application using Recharts for dynamic visualization.
   - Global user identity managed via `ProfileContext` (`GET/PUT /api/profile`).
   - 11 views: Overview, Clients, Portfolios, AI Agents, Market Intelligence, Risk Management, Compliance Center, Simulation Lab, Transactions & Audit, Reports, and Profile Settings.

2. **API Layer (`src/wealthpilot/api/routes.py`, `src/wealthpilot/models/schemas.py`)**
   - FastAPI REST router prefixed with `/api`, validated by Pydantic v2 schemas.
   - OpenAPI / Swagger UI available at `/docs`.

3. **Agent Orchestration Layer (`src/wealthpilot/agents/graph.py`)**
   - Stateful LangGraph `StateGraph` (`WorkflowState`) coordinating 6 sequential agents and persisting every node trace to `agent_executions`.

4. **Quantitative Finance & Forecasting Layer (`src/wealthpilot/finance/`)**
   - `metrics.py`: daily/monthly returns, annualized expected returns, PSD-regularized covariance matrices, portfolio volatility, Sharpe ratio, max drawdown, transaction costs.
   - `optimizer.py`: constrained CVXPY mean-variance optimizer with minimum-variance and safe-liquid fallbacks.
   - `forecasting.py`: Ridge regression 21-day forward projections with walk-forward out-of-sample RMSE and 95% empirical intervals.

5. **Risk, Compliance & Execution Layer (`src/wealthpilot/compliance/engine.py`, `src/wealthpilot/execution/ledger.py`)**
   - Independent deterministic validation of 9 safety invariants (`CLIENT_ISOLATION`, `UNAUTHORIZED_TRADE`, `IDEMPOTENCY_CHECK`, `PROHIBITED_ASSET`, `CASH_SUFFICIENCY`, `HOLDINGS_SUFFICIENCY`, `SINGLE_ASSET_LIMIT`, `EQUITY_EXPOSURE_LIMIT`, `LIQUIDITY_FLOOR`, `RISK_CEILING`).
   - Per-client `threading.Lock`, atomic SQLAlchemy rollback on failure, and SHA-256 hash-chained `AuditLog`.

6. **Simulation & Persistence Layer (`src/wealthpilot/simulation/engine.py`, `src/wealthpilot/models/orm.py`)**
   - Seeded 24-month multi-scenario simulation across 50 isolated clients and 8 asset classes.
   - SQLAlchemy 2.0 ORM supporting PostgreSQL 16 (Docker) and SQLite WAL (local development).

---

## Mermaid Architecture Overview

```mermaid
flowchart LR
    U["User / Browser"] --> UI["React 18 + Vite UI"]
    UI -->|REST /api/*| API["FastAPI Backend"]
    API --> LG["LangGraph 6-Agent Workflow"]
    API --> SIM["24M Simulation Engine"]
    LG --> OPT["CVXPY Optimizer"]
    LG --> MKT["KMeans & Ridge Forecast"]
    LG --> RISK["Risk Management"]
    RISK --> GATE["Deterministic Compliance Gate"]
    SIM --> GATE
    GATE --> LEDGER["Atomic Execution Ledger + SHA-256 Audit"]
    LEDGER --> DB[("PostgreSQL / SQLite")]
```
