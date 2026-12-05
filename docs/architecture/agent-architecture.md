# Multi-Agent Architecture

![WealthPilot AI Agent Workflow](diagrams/agent-workflow.png)

[Open Editable Draw.io Diagram](diagrams/agent-workflow.drawio) | [View Scalable SVG](diagrams/agent-workflow.svg)

WealthPilot AI coordinates six specialized agents inside a LangGraph `StateGraph` (`run_multi_agent_workflow` in `src/wealthpilot/agents/graph.py`).

---

## Agent Specifications

| # | Agent | Primary Responsibility | Inputs | Outputs | Failure Handling |
|---|---|---|---|---|---|
| 1 | `ClientProfilingAgent` | Retrieve client mandate, risk tolerance, horizon, liquidity floor, and prohibited assets | `client_id` | `client_profile` dict | Persists `FAILED` `AgentExecution` log, commits, sets `state["error"]`, halts downstream nodes |
| 2 | `MarketIntelligenceAgent` | Load DB prices or generate scenario-specific correlated series; compute returns, PSD covariance, KMeans regime, and Ridge 21D forecasts | `scenario`, `assets` | `market_insights` dict | Falls back from KMeans to rule-based `detect_market_regime` if sample size < 60 |
| 3 | `PortfolioOptimizationAgent` | Solve constrained CVXPY mean-variance problem and emit rebalancing trades (`SELL` before `BUY`) | `client_profile`, `market_insights` | `optimization_output`, `proposed_trades` | Falls back to minimum-variance optimization, then safe liquid allocation |
| 4 | `RiskManagementAgent` | Evaluate portfolio volatility, Sharpe, drawdown, concentration, equity exposure, and liquidity floor | `optimization_output`, `proposed_trades` | `risk_assessment`, `risk_approved_trades` | Blocks `BUY` trades if volatility/concentration/equity ceilings are breached; permits risk-reducing `SELL`s |
| 5 | `ComplianceAgent` | Independently validate every `risk_approved_trade` through `validate_trade` / `execute_trade_with_gate` | `risk_approved_trades`, `latest_prices`, `cov_matrix` | `compliance_results`, `executed_trades` | Rejects non-compliant trades, records `ComplianceEvent` & `AuditLog`, leaves portfolio unchanged |
| 6 | `PortfolioMonitoringAgent` | Query persisted `Portfolio`, `PortfolioHolding`, and `Trade` records; compute allocation drift and emit alerts | `client_id`, `optimization_output` | `monitoring_summary`, `monitoring_alerts` | Commits final `AgentExecution` and `AuditLog` entries atomically |

---

## Mermaid Workflow

```mermaid
flowchart TD
    REQ["POST /api/agents/run"] --> A1["1. ClientProfilingAgent"]
    A1 -->|Found| A2["2. MarketIntelligenceAgent"]
    A1 -->|Not Found| ERR["Commit FAILED Log & Halt"]
    A2 --> A3["3. PortfolioOptimizationAgent"]
    A3 --> A4["4. RiskManagementAgent"]
    A4 --> A5["5. ComplianceAgent (Deterministic Gate)"]
    A5 -->|Approved| EXEC["Atomic Trade Execution"]
    A5 -->|Rejected| REJ["Rejected Trade + ComplianceEvent"]
    EXEC --> A6["6. PortfolioMonitoringAgent"]
    REJ --> A6
    A6 --> END(["Commit AuditLog & Return State"])
```
