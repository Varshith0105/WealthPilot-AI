# Contributing to WealthPilot AI

Thank you for your interest in contributing to **WealthPilot AI**. Please follow these guidelines to keep the codebase deterministic, well-tested, and safe.

---

## 1. Local Development Setup

1. Clone the repository and create a Python 3.11+ virtual environment:
   ```bash
   python -m venv .venv
   # Windows PowerShell
   .\.venv\Scripts\Activate.ps1
   # Linux/macOS
   source .venv/bin/activate
   ```
2. Install backend dependencies in editable mode:
   ```bash
   pip install -e ".[dev]"
   ```
3. Install frontend dependencies:
   ```bash
   cd frontend
   npm install
   ```
4. Copy `.env.example` to `.env` if custom settings are needed.

---

## 2. Branch Naming & Commit Conventions

- **Branch naming**:
  - `feat/<short-description>` — new features or agent capabilities
  - `fix/<short-description>` — bug fixes or compliance repairs
  - `docs/<short-description>` — documentation and architecture diagrams
  - `test/<short-description>` — test coverage additions
- **Commit messages**: Use clear imperative summaries (e.g., `fix: clamp simulation client count and format 422 errors`, `docs: add system architecture diagrams`).

---

## 3. Coding Standards

- **Backend (Python 3.11+)**:
  - Maintain strict separation between AI/optimization proposals (`src/wealthpilot/agents/`, `src/wealthpilot/finance/`) and deterministic compliance authorization (`src/wealthpilot/compliance/engine.py`).
  - Never allow upstream agents to bypass `validate_trade` or `execute_trade_with_gate`.
  - Keep database operations atomic and preserve the SHA-256 `AuditLog` hash chain.
  - Use Pydantic v2 schemas in `src/wealthpilot/models/schemas.py` for all API request/response contracts.
- **Frontend (React 18 + TypeScript)**:
  - Keep strict TypeScript types in `frontend/src/types/api.ts`.
  - Preserve the minimalist light-theme fintech palette (`#F5F6F4`, `#FFFFFF`, `#030403`, `#5BD62A`, `#E7EAE6`).
  - Connect all charts and KPIs to backend API responses; never generate random frontend chart data.

---

## 4. Testing Requirements

Before opening a pull request, verify:

```powershell
# 1. Backend unit, compliance, concurrency, agent, and API integration tests
.\.venv\Scripts\pytest.exe tests/

# 2. Frontend TypeScript check and production bundle
cd frontend
npm.cmd run build
```

All tests and builds must pass without weakening compliance invariants or skipping assertions.

---

## 5. Pull Request Process

1. Rebase onto the latest `main` branch.
2. Describe the problem, implementation changes, and test evidence in the PR template.
3. Ensure no `.env` files, `.db` files, `node_modules/`, or `.venv/` artifacts are staged.
