"""LangGraph Multi-Agent Orchestrator for WealthPilot AI.

Coordinates:
  Client Profiling -> Market Intelligence -> Portfolio Optimization ->
  Risk Management -> Compliance & Execution Gate -> Portfolio Monitoring.
"""

import time
import uuid
from typing import Any, Dict, List, Optional, TypedDict

import numpy as np
import pandas as pd
from langgraph.graph import END, StateGraph
from sklearn.cluster import KMeans
from sqlalchemy.orm import Session

from wealthpilot.compliance.engine import validate_trade
from wealthpilot.database.seed import generate_correlated_market_series
from wealthpilot.execution.ledger import append_audit_log, execute_trade_with_gate
from wealthpilot.finance.forecasting import forecast_asset_prices
from wealthpilot.finance.metrics import (
    compute_covariance_matrix,
    compute_daily_returns,
    compute_expected_annual_returns,
    detect_market_regime,
    max_drawdown,
    portfolio_volatility,
    portfolio_weighted_return,
    sharpe_ratio,
)
from wealthpilot.finance.optimizer import generate_rebalancing_trades, optimize_portfolio
from wealthpilot.models.orm import (
    AgentExecution,
    Asset,
    Client,
    MarketPrice,
    Portfolio,
    PortfolioHolding,
    Trade,
)


class WorkflowState(TypedDict, total=False):
    run_id: str
    client_id: str
    scenario: str
    execute_trades: bool
    client_profile: Dict[str, Any]
    market_insights: Dict[str, Any]
    optimization_output: Dict[str, Any]
    proposed_trades: List[Dict[str, Any]]
    risk_assessment: Dict[str, Any]
    risk_approved_trades: List[Dict[str, Any]]
    compliance_results: List[Dict[str, Any]]
    executed_trades: List[Dict[str, Any]]
    monitoring_summary: Dict[str, Any]
    monitoring_alerts: List[str]
    agent_logs: List[Dict[str, Any]]
    error: Optional[str]


def _log_agent(
    db: Session,
    state: WorkflowState,
    agent_name: str,
    status: str,
    task_desc: str,
    input_summary: str,
    output_summary: str,
    duration_ms: float,
    next_node: str,
    error_msg: Optional[str] = None,
) -> None:
    db.add(
        AgentExecution(
            run_id=state["run_id"],
            client_id=state.get("client_id"),
            agent_name=agent_name,
            status=status,
            task_description=task_desc,
            output_summary=output_summary,
            error_message=error_msg,
            duration_ms=round(duration_ms, 2),
        )
    )
    logs = list(state.get("agent_logs", []))
    logs.append(
        {
            "agent_name": agent_name,
            "status": status,
            "task": task_desc,
            "input_summary": input_summary,
            "output_summary": output_summary,
            "duration_ms": round(duration_ms, 2),
            "error_details": error_msg,
            "next_node": next_node,
        }
    )
    state["agent_logs"] = logs


def _classify_regime_ml(daily_returns: pd.DataFrame) -> str:
    """Use scikit-learn KMeans on rolling 21-day return/volatility windows to label regime."""
    if daily_returns.empty or len(daily_returns) < 60:
        return detect_market_regime(daily_returns)
    port_ret = daily_returns.mean(axis=1)
    roll_ret = port_ret.rolling(21).mean().dropna() * 252.0
    roll_vol = port_ret.rolling(21).std().dropna() * np.sqrt(252.0)
    features = np.column_stack([roll_ret.to_numpy(), roll_vol.to_numpy()])
    if len(features) < 6:
        return detect_market_regime(daily_returns)
    try:
        kmeans = KMeans(n_clusters=3, n_init=5, random_state=42)
        labels = kmeans.fit_predict(features)
        latest_cluster = int(labels[-1])
        center_ret, center_vol = kmeans.cluster_centers_[latest_cluster]
        if center_vol > 0.20:
            return "HIGH_VOLATILITY"
        if center_ret > 0.10:
            return "BULL"
        if center_ret < -0.04:
            return "BEAR"
        return "NORMAL"
    except Exception:
        return detect_market_regime(daily_returns)


def run_multi_agent_workflow(
    db: Session,
    client_id: str,
    scenario: str = "normal",
    execute_trades: bool = False,
) -> WorkflowState:
    """Execute the full 6-agent LangGraph workflow for a single client."""
    run_id = f"RUN-{uuid.uuid4().hex[:10].upper()}"

    def node_client_profiling(state: WorkflowState) -> WorkflowState:
        t0 = time.perf_counter()
        cid = state["client_id"]
        client = db.query(Client).filter_by(id=cid).first()
        if not client or not client.constraints or not client.portfolio:
            dur = (time.perf_counter() - t0) * 1000
            err = f"Client '{cid}' not found or missing constraints/portfolio."
            _log_agent(
                db,
                state,
                "ClientProfilingAgent",
                "FAILED",
                f"Profile client {cid}",
                f"client_id={cid}",
                "Client lookup failed",
                dur,
                "END",
                err,
            )
            db.commit()
            state["error"] = err
            return state

        c = client.constraints
        profile = {
            "client_id": client.id,
            "name": client.name,
            "risk_profile": client.risk_profile,
            "horizon_years": client.investment_horizon_years,
            "objective": client.investment_objective,
            "initial_capital": client.initial_capital,
            "liquidity_requirement_pct": client.liquidity_requirement_pct,
            "cash_balance": client.portfolio.cash_balance,
            "total_value": client.portfolio.total_value,
            "max_single_asset_pct": c.max_single_asset_pct,
            "max_equity_pct": c.max_equity_pct,
            "max_volatility": c.max_volatility,
            "min_liquidity_pct": c.min_liquidity_pct,
            "allowed_categories": [x.strip() for x in c.allowed_categories.split(",") if x.strip()],
            "prohibited_assets": [x.strip() for x in c.prohibited_assets.split(",") if x.strip()],
        }
        state["client_profile"] = profile
        dur = (time.perf_counter() - t0) * 1000
        _log_agent(
            db,
            state,
            "ClientProfilingAgent",
            "COMPLETED",
            f"Extract constraints for {client.id}",
            f"client_id={client.id}",
            (
                f"Profile={client.risk_profile}, Horizon={client.investment_horizon_years}y, "
                f"MaxVol={c.max_volatility:.1%}, MaxEq={c.max_equity_pct:.1%}, "
                f"MinLiq={c.min_liquidity_pct:.1%}, Prohibited={profile['prohibited_assets'] or 'None'}"
            ),
            dur,
            "market_intelligence",
        )
        return state

    def node_market_intelligence(state: WorkflowState) -> WorkflowState:
        if state.get("error"):
            return state
        t0 = time.perf_counter()
        scen = state.get("scenario", "normal")
        assets = db.query(Asset).order_by(Asset.id).all()
        tickers = [a.ticker for a in assets]
        categories = {a.ticker: a.category for a in assets}
        asset_meta = {a.ticker: {"name": a.name, "category": a.category} for a in assets}

        rows = (
            db.query(MarketPrice, Asset.ticker)
            .join(Asset, MarketPrice.asset_id == Asset.id)
            .filter(MarketPrice.scenario == scen)
            .order_by(MarketPrice.price_date.asc())
            .all()
        )

        if rows:
            price_records = [{"date": mp.price_date, "ticker": t, "price": mp.price} for mp, t in rows]
            df_prices = pd.DataFrame(price_records).pivot(index="date", columns="ticker", values="price").sort_index()
            data_source = f"DB_MARKET_PRICES ({scen})"
        else:
            # Generate deterministic scenario-specific synthetic series for stress scenarios
            dates, series = generate_correlated_market_series(seed=42, days=504, scenario=scen)
            df_prices = pd.DataFrame(
                {t: [p for p, _ in series[t]] for t in tickers if t in series},
                index=dates,
            )
            data_source = f"SYNTHETIC_SCENARIO_GENERATOR ({scen})"

        daily_rets = compute_daily_returns(df_prices)
        exp_rets = compute_expected_annual_returns(daily_rets)
        cov_mat = compute_covariance_matrix(daily_rets)
        regime = _classify_regime_ml(daily_rets)
        latest_prices = {t: float(df_prices[t].iloc[-1]) for t in tickers if t in df_prices.columns}
        forecasts = forecast_asset_prices(df_prices, asset_meta, horizon_days=21, scenario=scen)

        # Rolling 21-day annualized market volatility
        recent_vol = float(daily_rets.tail(21).mean(axis=1).std() * np.sqrt(252.0)) if len(daily_rets) >= 21 else 0.0

        state["market_insights"] = {
            "scenario": scen,
            "data_source": data_source,
            "tickers": tickers,
            "categories": categories,
            "regime": regime,
            "recent_annualized_volatility": round(recent_vol, 4),
            "latest_prices": latest_prices,
            "expected_returns": {k: round(float(v), 6) for k, v in exp_rets.items()},
            "cov_matrix": cov_mat.to_dict(),
            "forecasts": forecasts,
        }
        dur = (time.perf_counter() - t0) * 1000
        _log_agent(
            db,
            state,
            "MarketIntelligenceAgent",
            "COMPLETED",
            "Analyze returns, covariance, forecasts & KMeans regime",
            f"scenario={scen}, assets={len(tickers)}",
            f"Regime={regime}, MarketVol={recent_vol:.2%}, Forecasts={len(forecasts)}, Days={len(df_prices)}",
            dur,
            "portfolio_optimization",
        )
        return state

    def node_portfolio_optimization(state: WorkflowState) -> WorkflowState:
        if state.get("error"):
            return state
        t0 = time.perf_counter()
        prof = state["client_profile"]
        mkt = state["market_insights"]
        tickers = mkt["tickers"]
        exp_rets = pd.Series(mkt["expected_returns"])
        cov_df = pd.DataFrame(mkt["cov_matrix"]).reindex(index=tickers, columns=tickers)

        opt = optimize_portfolio(
            tickers=tickers,
            categories=mkt["categories"],
            expected_returns=exp_rets,
            cov_matrix=cov_df,
            risk_profile=prof["risk_profile"],
            max_single_asset_pct=prof["max_single_asset_pct"],
            max_equity_pct=prof["max_equity_pct"],
            max_volatility=prof["max_volatility"],
            min_liquidity_pct=prof["min_liquidity_pct"],
            allowed_categories=prof["allowed_categories"],
            prohibited_assets=prof["prohibited_assets"],
        )

        holdings = (
            db.query(PortfolioHolding, Asset.ticker)
            .join(Asset, PortfolioHolding.asset_id == Asset.id)
            .filter(PortfolioHolding.client_id == prof["client_id"])
            .all()
        )
        cur_qty = {t: h.quantity for h, t in holdings}

        raw_trades = generate_rebalancing_trades(
            current_holdings=cur_qty,
            target_weights=opt.weights,
            prices=mkt["latest_prices"],
            total_portfolio_value=prof["total_value"],
            min_trade_value=1000.0,
        )
        proposed = [
            {"ticker": t, "side": s, "quantity": q}
            for t, s, q in raw_trades
        ]

        state["optimization_output"] = {
            "weights": opt.weights,
            "expected_return": opt.expected_return,
            "expected_volatility": opt.expected_volatility,
            "sharpe_ratio": opt.sharpe_ratio,
            "feasible": opt.feasible,
            "solver_status": opt.solver_status,
            "message": opt.message,
        }
        state["proposed_trades"] = proposed
        dur = (time.perf_counter() - t0) * 1000
        _log_agent(
            db,
            state,
            "PortfolioOptimizationAgent",
            "COMPLETED",
            "Run CVXPY constrained optimization",
            f"profile={prof['risk_profile']}, regime={mkt['regime']}",
            (
                f"Feasible={opt.feasible}, Status={opt.solver_status}, "
                f"ExpRet={opt.expected_return:.2%}, ExpVol={opt.expected_volatility:.2%}, "
                f"Sharpe={opt.sharpe_ratio:.2f}, ProposedTrades={len(proposed)}"
            ),
            dur,
            "risk_management",
        )
        return state

    def node_risk_management(state: WorkflowState) -> WorkflowState:
        if state.get("error"):
            return state
        t0 = time.perf_counter()
        prof = state["client_profile"]
        mkt = state["market_insights"]
        opt_out = state["optimization_output"]
        proposed = state.get("proposed_trades", [])

        tickers = mkt["tickers"]
        categories = mkt["categories"]
        weights = opt_out["weights"]

        # Compute concentration, equity exposure, liquidity ratio on target weights
        max_asset_w = max(weights.values(), default=0.0)
        equity_w = sum(weights.get(t, 0.0) for t in tickers if categories.get(t) == "equity")
        liquid_w = sum(weights.get(t, 0.0) for t in tickers if categories.get(t) == "liquid")

        # Current portfolio drawdown from persisted record
        portfolio = db.query(Portfolio).filter_by(client_id=prof["client_id"]).first()
        cur_dd = portfolio.max_drawdown if portfolio else 0.0

        # Estimate scenario-implied drawdown from volatility
        est_vol = opt_out["expected_volatility"]
        est_sharpe = opt_out["sharpe_ratio"]
        warnings: List[str] = []
        violations: List[str] = []

        if est_vol > prof["max_volatility"] + 1e-4:
            violations.append(
                f"Expected volatility {est_vol:.2%} exceeds ceiling {prof['max_volatility']:.2%}."
            )
        elif est_vol > prof["max_volatility"] * 0.90:
            warnings.append(f"Volatility utilization >90% ({est_vol:.2%} / {prof['max_volatility']:.2%}).")

        if max_asset_w > prof["max_single_asset_pct"] + 1e-4:
            violations.append(
                f"Max single-asset weight {max_asset_w:.2%} exceeds limit {prof['max_single_asset_pct']:.2%}."
            )
        if equity_w > prof["max_equity_pct"] + 1e-4:
            violations.append(
                f"Equity exposure {equity_w:.2%} exceeds limit {prof['max_equity_pct']:.2%}."
            )
        if liquid_w < prof["min_liquidity_pct"] - 1e-4:
            warnings.append(
                f"Target liquid asset weight {liquid_w:.2%} below floor {prof['min_liquidity_pct']:.2%} (cash buffer covers remainder)."
            )
        if mkt["regime"] in ("BEAR", "HIGH_VOLATILITY"):
            warnings.append(f"Elevated market stress detected ({mkt['regime']}).")

        if not violations:
            approved_by_risk = proposed
        else:
            # Block risk-increasing BUY trades, allow only risk-reducing SELL trades
            approved_by_risk = [t for t in proposed if t["side"] == "SELL"]

        state["risk_assessment"] = {
            "expected_volatility": est_vol,
            "max_volatility": prof["max_volatility"],
            "sharpe_ratio": est_sharpe,
            "current_max_drawdown": cur_dd,
            "max_single_asset_weight": round(max_asset_w, 4),
            "equity_exposure": round(equity_w, 4),
            "liquid_exposure": round(liquid_w, 4),
            "violations": violations,
            "warnings": warnings,
            "approved_trade_count": len(approved_by_risk),
            "blocked_trade_count": len(proposed) - len(approved_by_risk),
        }
        state["risk_approved_trades"] = approved_by_risk

        dur = (time.perf_counter() - t0) * 1000
        status_msg = (
            f"Vol={est_vol:.2%}, Sharpe={est_sharpe:.2f}, Eq={equity_w:.1%}, "
            f"Violations={len(violations)}, Warnings={len(warnings)}, ApprovedTrades={len(approved_by_risk)}/{len(proposed)}"
        )
        _log_agent(
            db,
            state,
            "RiskManagementAgent",
            "COMPLETED",
            "Evaluate volatility, Sharpe, drawdown, concentration & liquidity",
            f"proposed_trades={len(proposed)}, max_vol={prof['max_volatility']:.1%}",
            status_msg,
            dur,
            "compliance_execution",
        )
        return state

    def node_compliance_and_execution(state: WorkflowState) -> WorkflowState:
        if state.get("error"):
            return state
        t0 = time.perf_counter()
        prof = state["client_profile"]
        mkt = state["market_insights"]
        tickers = mkt["tickers"]
        cov_np = pd.DataFrame(mkt["cov_matrix"]).reindex(index=tickers, columns=tickers).to_numpy(dtype=float)

        comp_results: List[Dict[str, Any]] = []
        exec_results: List[Dict[str, Any]] = []

        for tr in state.get("risk_approved_trades", []):
            if state.get("execute_trades", False):
                decision, trade_obj = execute_trade_with_gate(
                    db=db,
                    client_id=prof["client_id"],
                    ticker=tr["ticker"],
                    side=tr["side"],
                    quantity=tr["quantity"],
                    market_prices=mkt["latest_prices"],
                    cov_matrix=cov_np,
                    asset_tickers_order=tickers,
                    actor="LangGraphOrchestrator",
                    auto_commit=False,
                )
                comp_results.append({
                    "ticker": tr["ticker"],
                    "side": tr["side"],
                    "quantity": tr["quantity"],
                    "approved": decision.approved,
                    "reasons": decision.rejection_reasons,
                })
                if trade_obj and trade_obj.status == "EXECUTED":
                    exec_results.append({
                        "trade_id": trade_obj.id,
                        "ticker": tr["ticker"],
                        "side": tr["side"],
                        "quantity": tr["quantity"],
                        "status": trade_obj.status,
                    })
            else:
                decision = validate_trade(
                    db=db,
                    client_id=prof["client_id"],
                    ticker=tr["ticker"],
                    side=tr["side"],
                    quantity=tr["quantity"],
                    market_prices=mkt["latest_prices"],
                    cov_matrix=cov_np,
                    asset_tickers_order=tickers,
                )
                comp_results.append({
                    "ticker": tr["ticker"],
                    "side": tr["side"],
                    "quantity": tr["quantity"],
                    "approved": decision.approved,
                    "reasons": decision.rejection_reasons,
                })

        state["compliance_results"] = comp_results
        state["executed_trades"] = exec_results
        dur = (time.perf_counter() - t0) * 1000
        approved_cnt = sum(1 for c in comp_results if c["approved"])
        rejected_cnt = len(comp_results) - approved_cnt
        _log_agent(
            db,
            state,
            "ComplianceAgent",
            "COMPLETED",
            "Independently validate trades via deterministic gate",
            f"risk_approved={len(state.get('risk_approved_trades', []))}, execute={state.get('execute_trades', False)}",
            f"Validated={len(comp_results)}, Approved={approved_cnt}, Rejected={rejected_cnt}, Executed={len(exec_results)}",
            dur,
            "portfolio_monitoring",
        )
        return state

    def node_monitoring(state: WorkflowState) -> WorkflowState:
        if state.get("error"):
            return state
        t0 = time.perf_counter()
        prof = state["client_profile"]
        cid = prof["client_id"]
        target_weights = state["optimization_output"]["weights"]
        risk_ass = state.get("risk_assessment", {})

        # Query actual persisted portfolio & holdings
        db.flush()
        portfolio = db.query(Portfolio).filter_by(client_id=cid).first()
        holdings_rows = (
            db.query(PortfolioHolding, Asset.ticker)
            .join(Asset, PortfolioHolding.asset_id == Asset.id)
            .filter(PortfolioHolding.client_id == cid)
            .all()
        )
        actual_weights = {t: h.weight for h, t in holdings_rows}
        all_tickers = set(target_weights.keys()) | set(actual_weights.keys())
        drift_by_asset = {
            t: round(actual_weights.get(t, 0.0) - target_weights.get(t, 0.0), 4)
            for t in sorted(all_tickers)
        }
        max_drift = max((abs(v) for v in drift_by_asset.values()), default=0.0)

        # Monitor persisted executed & rejected transactions for this client
        client_exec_cnt = db.query(Trade).filter_by(client_id=cid, status="EXECUTED").count()
        client_rej_cnt = db.query(Trade).filter_by(client_id=cid, status="REJECTED").count()

        alerts: List[str] = list(risk_ass.get("warnings", []))
        rebalance_recs: List[str] = []
        if max_drift >= 0.05:
            alerts.append(f"Allocation drift detected: max single-asset drift {max_drift:.1%} (>= 5.0%).")
            for t, d in drift_by_asset.items():
                if abs(d) >= 0.05:
                    action = "REDUCE" if d > 0 else "INCREASE"
                    rebalance_recs.append(f"{action} {t} by {abs(d):.1%}")

        state["monitoring_alerts"] = alerts
        state["monitoring_summary"] = {
            "client_id": cid,
            "total_value": portfolio.total_value if portfolio else prof["total_value"],
            "cash_balance": portfolio.cash_balance if portfolio else prof["cash_balance"],
            "unrealized_return_pct": portfolio.unrealized_return_pct if portfolio else 0.0,
            "max_drift_pct": round(max_drift * 100.0, 2),
            "rebalance_recommendations": rebalance_recs,
            "client_executed_trades": client_exec_cnt,
            "client_rejected_trades": client_rej_cnt,
        }

        dur = (time.perf_counter() - t0) * 1000
        _log_agent(
            db,
            state,
            "PortfolioMonitoringAgent",
            "COMPLETED",
            "Track persisted valuation, drift & transaction history",
            f"client_id={cid}, executed_now={len(state.get('executed_trades', []))}",
            (
                f"NAV=${state['monitoring_summary']['total_value']:,.2f}, "
                f"MaxDrift={max_drift:.1%}, Alerts={len(alerts)}, "
                f"ClientTrades(Exec={client_exec_cnt}, Rej={client_rej_cnt})"
            ),
            dur,
            "END",
        )
        append_audit_log(
            db,
            event_type="AGENT_WORKFLOW",
            client_id=cid,
            actor="LangGraphOrchestrator",
            action="COMPLETE_WORKFLOW",
            outcome="SUCCESS",
            details_dict={
                "run_id": state["run_id"],
                "alerts": alerts,
                "max_drift_pct": state["monitoring_summary"]["max_drift_pct"],
            },
        )
        db.commit()
        return state

    graph = StateGraph(WorkflowState)
    graph.add_node("client_profiling", node_client_profiling)
    graph.add_node("market_intelligence", node_market_intelligence)
    graph.add_node("portfolio_optimization", node_portfolio_optimization)
    graph.add_node("risk_management", node_risk_management)
    graph.add_node("compliance_execution", node_compliance_and_execution)
    graph.add_node("portfolio_monitoring", node_monitoring)

    graph.set_entry_point("client_profiling")
    graph.add_edge("client_profiling", "market_intelligence")
    graph.add_edge("market_intelligence", "portfolio_optimization")
    graph.add_edge("portfolio_optimization", "risk_management")
    graph.add_edge("risk_management", "compliance_execution")
    graph.add_edge("compliance_execution", "portfolio_monitoring")
    graph.add_edge("portfolio_monitoring", END)

    app_graph = graph.compile()
    initial_state: WorkflowState = {
        "run_id": run_id,
        "client_id": client_id,
        "scenario": scenario,
        "execute_trades": execute_trades,
        "agent_logs": [],
    }
    return app_graph.invoke(initial_state)
