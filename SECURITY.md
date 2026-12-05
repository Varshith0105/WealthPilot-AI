# Security Policy

## Supported Versions

| Version | Supported |
|---|---|
| `1.0.x` (`main`) | Yes |

---

## Reporting a Vulnerability

Please **do not** open public GitHub issues for security vulnerabilities.

Instead, report security concerns privately using **GitHub Private Vulnerability Reporting / Security Advisories** (`Security` → `Advisories` → `Report a vulnerability`) on the repository.

When reporting, please include:
1. Affected file paths, endpoints, or components.
2. Steps to reproduce or a minimal proof-of-concept.
3. Potential impact (e.g., compliance gate bypass, cross-client data leakage, audit chain tampering).

---

## Security Architecture & Known Limitations

- **Compliance Gate Isolation**: Trade execution is gated by `validate_trade` and `execute_trade_with_gate` (`src/wealthpilot/compliance/engine.py` and `src/wealthpilot/execution/ledger.py`). Upstream AI/LangGraph recommendations cannot bypass these deterministic checks.
- **Secret Management**: Never commit `.env` files or API keys. `.env.example` contains safe defaults (`LLM_PROVIDER=deterministic` requires zero external keys).
- **Authentication Scope**: WealthPilot AI is a synthetic simulation and engineering platform. Currently, `/api/profile` uses an optional `X-User-Key` header (defaulting to `"default"`), and client endpoints are unauthenticated local/demo routes. Production deployment requires adding JWT/OAuth2 authentication and RBAC middleware.
- **Concurrency Locking**: Per-client execution locks use in-process `threading.Lock`. Multi-worker deployments require PostgreSQL `SELECT ... FOR UPDATE` or distributed locks.
