# API Reference

Base URL (local): `http://localhost:8000` | Interactive Swagger UI: `http://localhost:8000/docs`

---

## Endpoint Summary

| Method | Endpoint | Description | Auth / Header | Response Model |
|---|---|---|---|---|
| `GET` | `/api/health` | System health, DB connection, seeded client/asset counts | None | `HealthResponse` |
| `GET` | `/api/dashboard/summary` | Aggregate AUM, NAV, return, client distribution, allocation, performance, agent statuses | None | `DashboardSummaryOut` |
| `GET` | `/api/clients` | Paginated client list (`page`, `page_size`, `search`, `risk_profile`, `min_value`) | None | `PaginatedClientsOut` |
| `GET` | `/api/clients/{client_id}` | Client summary, mandate constraints, and holdings | None | `ClientDetailOut` |
| `GET` | `/api/portfolios` | List up to 50 client portfolios | None | `List[PortfolioOut]` |
| `GET` | `/api/portfolios/{client_id}` | Portfolio NAV, metrics, holdings, actual vs. target category allocation | None | `PortfolioOut` |
| `GET` | `/api/agents/status` | Recent LangGraph agent execution logs | None | `List[AgentExecutionOut]` |
| `POST` | `/api/agents/run` | Execute 6-agent LangGraph workflow for `client_id` & `scenario` | None | JSON workflow result |
| `GET` | `/api/market/overview` | Asset metrics, KMeans regime, price/vol series, 21D Ridge forecasts (`?scenario=`) | None | JSON market overview |
| `GET` | `/api/risk/overview` | Portfolio volatility, Sharpe, drawdown, utilization alerts | None | JSON risk overview |
| `GET` | `/api/compliance/summary` | Validation counts, rules catalog, recent compliance events | None | JSON compliance summary |
| `POST` | `/api/compliance/validate` | Validate (and optionally execute) a proposed trade via deterministic gate | None | `TradeValidationResponse` |
| `GET` | `/api/compliance/audit-logs` | Hash-chained audit log entries (`limit`, `client_id`) | None | `List[AuditLogOut]` |
| `GET` | `/api/transactions` | Trade execution & rejection ledger (`limit`, `client_id`, `status`) | None | `List[TradeOut]` |
| `POST` | `/api/simulation/run` | Run deterministic multi-month scenario simulation (`months` 1–36, `num_clients` 1–50) | None | `SimulationOut` |
| `GET` | `/api/simulations` | List recent simulation runs | None | `List[SimulationOut]` |
| `GET` | `/api/simulation/{simulation_id}` | Get simulation summary | None | `SimulationOut` |
| `GET` | `/api/simulation/{simulation_id}/results` | Get monthly trajectory results for a simulation | None | `List[SimulationMonthOut]` |
| `GET` | `/api/reports/performance` | Performance by risk profile & recent simulation summaries | None | JSON performance report |
| `GET` | `/api/reports/compliance` | Trade evaluation, execution, rejection, breach, and audit counts | None | JSON compliance report |
| `GET` | `/api/profile` | Retrieve user display profile & computed avatar initials | Optional `X-User-Key` | `UserProfileOut` |
| `PUT` | `/api/profile` | Update & persist user display name (trimmed, non-empty) | Optional `X-User-Key` | `UserProfileOut` |

---

## Example Requests

### Validate a Prohibited Trade
```bash
curl -X POST http://localhost:8000/api/compliance/validate \
  -H "Content-Type: application/json" \
  -d '{"client_id":"WP-C001","ticker":"CORP_HY","side":"BUY","quantity":25,"execute_if_approved":true}'
```

### Update Global User Profile
```bash
curl -X PUT http://localhost:8000/api/profile \
  -H "Content-Type: application/json" \
  -d '{"display_name":"Varshith Julakanti"}'
```
