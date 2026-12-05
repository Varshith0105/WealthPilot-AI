# Testing & Quality Assurance

WealthPilot AI separates automated backend verification (isolated temporary SQLite databases per test) from frontend build and browser verification.

---

## Test Suites (`tests/`)

| File | Scope | What It Verifies |
|---|---|---|
| `tests/test_clients_and_finance.py` | Unit & Property-Based (Hypothesis) | 50 unique clients seeded, returns/covariance/PSD/Sharpe/drawdown, CVXPY constraint satisfaction, non-negative volatility |
| `tests/test_compliance_and_execution.py` | Adversarial & Concurrency | Prohibited assets, insufficient cash/holdings, invalid inputs, equity/concentration breaches, idempotency, SHA-256 audit chain, `ThreadPoolExecutor` safety |
| `tests/test_simulation_and_api.py` | Integration & E2E | 24M/50-client & 12M/20-client simulations (0 breaches), LangGraph 6-agent workflow, FastAPI `TestClient` routes |
| `tests/test_agents_and_forecasting.py` | Agents & Forecasting | Conservative/Moderate/Aggressive workflows, failed-client persistence, KMeans regimes & Ridge forecasts across all 8 scenarios, `/api/market/overview` & `/api/reports/*` |
| `tests/test_profile.py` | Profile Persistence & Isolation | Default `"Admin"` state, trimming & `"VJ"` initials, empty/whitespace `422` rejection, `X-User-Key` user isolation |

---

## Running Tests

```powershell
# Backend test suite (23 tests)
.\.venv\Scripts\pytest.exe tests/

# Frontend TypeScript check & Vite production bundle
cd frontend
npm.cmd run build
```
