# Database Architecture

![WealthPilot AI Database ER Diagram](diagrams/database-er.png)

[Open Editable Draw.io Diagram](diagrams/database-er.drawio) | [View Scalable SVG](diagrams/database-er.svg)

WealthPilot AI uses SQLAlchemy 2.0 declarative ORM models (`src/wealthpilot/models/orm.py`) with foreign-key enforcement (`PRAGMA foreign_keys=ON` and `PRAGMA journal_mode=WAL` on SQLite; native ACID transactions on PostgreSQL 16).

---

## Entity Inventory (15 Tables)

| Table | Primary Key | Foreign Keys | Purpose |
|---|---|---|---|
| `clients` | `id` (`String(32)`) | — | 50 isolated synthetic client accounts (`WP-C001`..`WP-C050`) |
| `client_constraints` | `id` (`Integer`) | `client_id` → `clients.id` (1:1) | Per-client risk ceilings, equity limits, liquidity floor, prohibited assets |
| `assets` | `id` (`Integer`) | — | 8 synthetic asset classes (`EQ_US`, `EQ_GLB`, `GOV_10Y`, `GOV_SHORT`, `CORP_IG`, `CORP_HY`, `GOLD_SPOT`, `LIQ_MMF`) |
| `market_prices` | `id` (`Integer`) | `asset_id` → `assets.id` | Daily synthetic prices and returns indexed by `(scenario, price_date)` |
| `portfolios` | `id` (`Integer`) | `client_id` → `clients.id` (1:1) | Cash balance, invested value, total NAV, volatility, Sharpe, max drawdown |
| `portfolio_holdings` | `id` (`Integer`) | `portfolio_id`, `client_id`, `asset_id` | Position quantities, average cost, market price, market value, weight |
| `trades` | `id` (`String(64)`) | `client_id`, `asset_id` | Execution ledger with unique `idempotency_key`, costs, status, and decision |
| `trade_approvals` | `id` (`Integer`) | `trade_id`, `client_id` | Per-trade JSON snapshot of all deterministic rule checks |
| `compliance_rules` | `id` (`Integer`) | — | Catalog of enforced compliance rules and severities |
| `compliance_events` | `id` (`Integer`) | `client_id` | Audit trail of every `APPROVED` and `REJECTED` compliance evaluation |
| `agent_executions` | `id` (`Integer`) | — | Per-node LangGraph execution logs (`run_id`, `duration_ms`, `status`) |
| `simulations` | `id` (`String(64)`) | — | Metadata and summary KPIs for multi-month scenario simulations |
| `simulation_results` | `id` (`Integer`) | `simulation_id` → `simulations.id` | Monthly trajectory points (`total_aum`, `sharpe_ratio`, `max_drawdown`, `regime`) |
| `audit_logs` | `id` (`Integer`) | — | Tamper-evident SHA-256 hash-chained log (`payload_hash`, `previous_hash`) |
| `user_profiles` | `id` (`Integer`) | — | Persistent global user profile (`user_key`, `display_name`, `role_title`) |
