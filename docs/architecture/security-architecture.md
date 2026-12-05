# Security & Compliance Gate Architecture

WealthPilot AI enforces a strict **trust boundary** between upstream AI/optimization proposals and persistent portfolio execution.

---

## 1. Deterministic Compliance Gate (`src/wealthpilot/compliance/engine.py`)

No trade proposed by `PortfolioOptimizationAgent`, `SimulationEngine`, or API clients can mutate portfolio holdings without passing `validate_trade(...)` inside `execute_trade_with_gate(...)`:

1. **Unauthorized Trade Prevention (`UNAUTHORIZED_TRADE`)**: Rejects non-`BUY`/`SELL` sides and non-finite or non-positive quantities.
2. **Idempotency Guard (`IDEMPOTENCY_CHECK`)**: Rejects duplicate `idempotency_key` submissions.
3. **Client Isolation (`CLIENT_ISOLATION`)**: Verifies client, constraints, and portfolio ownership match `client_id`.
4. **Prohibited Asset & Category (`PROHIBITED_ASSET`)**: Rejects `BUY` orders for prohibited tickers (e.g., `CORP_HY` for conservative accounts) or disallowed asset categories.
5. **Cash Sufficiency (`CASH_SUFFICIENCY`)**: Rejects `BUY` orders where `gross_amount + transaction_cost > cash_balance`.
6. **Holdings Sufficiency (`HOLDINGS_SUFFICIENCY`)**: Rejects `SELL` orders exceeding held quantity.
7. **Single Asset Concentration (`SINGLE_ASSET_LIMIT`)**: Rejects `BUY` orders pushing post-trade asset weight above `max_single_asset_pct`.
8. **Equity Exposure Ceiling (`EQUITY_EXPOSURE_LIMIT`)**: Rejects `BUY` orders pushing total equity weight above `max_equity_pct`.
9. **Liquidity Floor (`LIQUIDITY_FLOOR`)**: Rejects non-liquid `BUY` orders dropping `cash + liquid` below `min_liquidity_pct`.
10. **Volatility Ceiling (`RISK_CEILING`)**: Rejects non-liquid `BUY` orders pushing post-trade portfolio volatility above `max_volatility`.

---

## 2. Atomic Execution & Tamper-Evident Audit Chain

- **Per-Client Locking**: `_get_client_lock(client_id)` serializes concurrent trade submissions per client.
- **Atomic Rollback**: Any exception during cash/holdings mutation triggers `db.rollback()`.
- **SHA-256 Hash Chain**: `append_audit_log` computes `SHA256(previous_hash | canonical_json_details)` for every event (`SYSTEM_SEED`, `TRADE_EXECUTED`, `TRADE_REJECTED`, `AGENT_WORKFLOW`, `SIMULATION_COMPLETED`, `PROFILE_UPDATED`).

---

## 3. Known Security Limitations

- Client/portfolio/simulation endpoints do not currently enforce JWT/OAuth2 authentication; `/api/profile` uses an optional `X-User-Key` header defaulting to `"default"`.
- In-process `threading.Lock` applies to single-worker deployments; horizontal scaling requires PostgreSQL `SELECT ... FOR UPDATE` or distributed locks.
