"""FastAPI REST API routes for WealthPilot AI."""

import time
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import desc, func
from sqlalchemy.orm import Session, joinedload

from wealthpilot import __version__
from wealthpilot.agents.graph import _classify_regime_ml, run_multi_agent_workflow
from wealthpilot.compliance.engine import validate_trade
from wealthpilot.config import get_settings
from wealthpilot.database.seed import PROFILE_TEMPLATES, generate_correlated_market_series
from wealthpilot.database.session import get_db
from wealthpilot.execution.ledger import append_audit_log, execute_trade_with_gate
from wealthpilot.finance.forecasting import forecast_asset_prices
from wealthpilot.finance.metrics import (
    compute_covariance_matrix,
    compute_daily_returns,
    compute_expected_annual_returns,
    detect_market_regime,
)
from wealthpilot.models.orm import (
    AgentExecution,
    Asset,
    AuditLog,
    Client,
    ComplianceEvent,
    ComplianceRule,
    MarketPrice,
    Portfolio,
    PortfolioHolding,
    Simulation,
    SimulationResult,
    Trade,
    UserProfile,
)
from wealthpilot.models.schemas import (
    AgentExecutionOut,
    AgentRunRequest,
    AuditLogOut,
    ClientConstraintOut,
    ClientDetailOut,
    ClientSummaryOut,
    DashboardSummaryOut,
    HealthResponse,
    HoldingOut,
    PaginatedClientsOut,
    PortfolioOut,
    RuleCheckResult,
    SimulationMonthOut,
    SimulationOut,
    SimulationRunRequest,
    TradeOut,
    TradeValidationRequest,
    TradeValidationResponse,
    UserProfileOut,
    UserProfileUpdate,
)
from wealthpilot.simulation.engine import run_simulation

router = APIRouter(prefix="/api")

_MARKET_CACHE: Dict[str, tuple[float, Dict[str, Any]]] = {}
_MARKET_CACHE_TTL_SEC = 300.0
_DASHBOARD_CACHE: Optional[tuple[float, DashboardSummaryOut]] = None
_DASHBOARD_CACHE_TTL_SEC = 15.0


def _invalidate_dashboard_cache() -> None:
    global _DASHBOARD_CACHE
    _DASHBOARD_CACHE = None


def _build_client_summary(c: Client) -> ClientSummaryOut:
    p = c.portfolio
    return ClientSummaryOut(
        id=c.id,
        name=c.name,
        email=c.email,
        risk_profile=c.risk_profile,
        investment_horizon_years=c.investment_horizon_years,
        investment_objective=c.investment_objective,
        initial_capital=c.initial_capital,
        liquidity_requirement_pct=c.liquidity_requirement_pct,
        portfolio_value=p.total_value if p else c.initial_capital,
        cash_balance=p.cash_balance if p else c.initial_capital,
        unrealized_return_pct=p.unrealized_return_pct if p else 0.0,
        annualized_volatility=p.annualized_volatility if p else 0.0,
        sharpe_ratio=p.sharpe_ratio if p else 0.0,
        max_drawdown=p.max_drawdown if p else 0.0,
        compliance_status=p.compliance_status if p else "COMPLIANT",
    )


@router.get("/health", response_model=HealthResponse, tags=["System"])
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    settings = get_settings()
    clients_count = db.query(Client).count()
    assets_count = db.query(Asset).count()
    return HealthResponse(
        status="healthy",
        app_name=settings.app_name,
        version=__version__,
        database_connected=True,
        clients_count=clients_count,
        assets_count=assets_count,
    )


@router.get("/dashboard/summary", response_model=DashboardSummaryOut, tags=["Dashboard"])
def dashboard_summary(db: Session = Depends(get_db)) -> DashboardSummaryOut:
    global _DASHBOARD_CACHE
    now = time.monotonic()
    if _DASHBOARD_CACHE and (now - _DASHBOARD_CACHE[0]) < _DASHBOARD_CACHE_TTL_SEC:
        return _DASHBOARD_CACHE[1]

    portfolios = db.query(Portfolio).all()
    clients = db.query(Client).all()
    total_aum = sum(c.initial_capital for c in clients)
    total_val = sum(p.total_value for p in portfolios)
    overall_ret = ((total_val - total_aum) / max(total_aum, 1e-6)) * 100.0

    # Category allocation across all holdings
    holdings = (
        db.query(PortfolioHolding, Asset.category)
        .join(Asset, PortfolioHolding.asset_id == Asset.id)
        .all()
    )
    cat_totals: Dict[str, float] = {
        "equity": 0.0,
        "gov_bond": 0.0,
        "corp_bond": 0.0,
        "gold": 0.0,
        "liquid": 0.0,
    }
    for h, cat in holdings:
        cat_totals[cat] = cat_totals.get(cat, 0.0) + h.market_value
    cash_total = sum(p.cash_balance for p in portfolios)
    cat_totals["liquid"] = cat_totals.get("liquid", 0.0) + cash_total
    denom = max(sum(cat_totals.values()), 1e-6)
    category_allocation = {k: round((v / denom) * 100.0, 2) for k, v in cat_totals.items()}

    # Compliance stats (single grouped query)
    total_validations = db.query(func.count(ComplianceEvent.id)).scalar() or 0
    trade_counts = dict(
        db.query(Trade.status, func.count(Trade.id)).group_by(Trade.status).all()
    )
    approved_trades = int(trade_counts.get("EXECUTED", 0))
    rejected_trades = int(trade_counts.get("REJECTED", 0))
    compliance_violations = (
        db.query(func.count(Trade.id))
        .filter(Trade.status == "EXECUTED", Trade.compliance_decision != "APPROVED")
        .scalar()
        or 0
    )
    client_dist: Dict[str, int] = {"conservative": 0, "moderate": 0, "aggressive": 0}
    for c in clients:
        client_dist[c.risk_profile] = client_dist.get(c.risk_profile, 0) + 1

    # Performance series: from latest completed simulation or synthetic market index
    latest_sim = db.query(Simulation).order_by(Simulation.created_at.desc()).first()
    perf_series: List[Dict[str, Any]] = []
    if latest_sim:
        sim_rows = (
            db.query(SimulationResult)
            .filter_by(simulation_id=latest_sim.id)
            .order_by(SimulationResult.month.asc())
            .all()
        )
        for sr in sim_rows:
            perf_series.append({
                "label": f"M{sr.month:02d}",
                "month": sr.month,
                "portfolio_value": sr.total_aum,
                "return_pct": sr.cumulative_return_pct,
                "regime": sr.regime,
            })
    else:
        # Build 24 monthly points from seeded market prices
        rows = (
            db.query(MarketPrice, Asset.ticker)
            .join(Asset, MarketPrice.asset_id == Asset.id)
            .filter(MarketPrice.scenario == "normal")
            .order_by(MarketPrice.price_date.asc())
            .all()
        )
        if rows:
            df = pd.DataFrame(
                [{"date": mp.price_date, "ticker": t, "price": mp.price} for mp, t in rows]
            ).pivot(index="date", columns="ticker", values="price").sort_index()
            df.index = pd.to_datetime(df.index)
            monthly = df.resample("ME").last()
            base_idx = monthly.mean(axis=1)
            first_val = float(base_idx.iloc[0])
            for idx, (dt, val) in enumerate(base_idx.items(), start=1):
                ret_pct = ((float(val) - first_val) / max(first_val, 1e-6)) * 100.0
                perf_series.append({
                    "label": dt.strftime("%b %y"),
                    "month": idx,
                    "portfolio_value": round(total_aum * (1.0 + ret_pct / 100.0), 2),
                    "return_pct": round(ret_pct, 2),
                    "regime": "NORMAL",
                })

    # Recent activity from audit logs
    audits = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(8).all()
    recent_activity = [
        {
            "id": a.id,
            "event_type": a.event_type,
            "client_id": a.client_id,
            "actor": a.actor,
            "action": a.action,
            "outcome": a.outcome,
            "created_at": a.created_at.isoformat(),
        }
        for a in audits
    ]

    # Latest status per agent
    agent_names = [
        "ClientProfilingAgent",
        "MarketIntelligenceAgent",
        "PortfolioOptimizationAgent",
        "RiskManagementAgent",
        "ComplianceAgent",
        "PortfolioMonitoringAgent",
    ]
    agent_statuses = []
    for name in agent_names:
        last_exec = (
            db.query(AgentExecution)
            .filter_by(agent_name=name)
            .order_by(AgentExecution.id.desc())
            .first()
        )
        agent_statuses.append({
            "agent_name": name,
            "status": last_exec.status if last_exec else "READY",
            "last_task": last_exec.task_description if last_exec else "Awaiting orchestration trigger",
            "output_summary": last_exec.output_summary if last_exec else "Standby",
            "duration_ms": last_exec.duration_ms if last_exec else 0.0,
            "last_run": last_exec.created_at.isoformat() if last_exec else None,
        })

    summary_out = DashboardSummaryOut(
        total_aum=round(total_aum, 2),
        total_portfolio_value=round(total_val, 2),
        overall_return_pct=round(overall_ret, 2),
        active_clients=len(clients),
        compliance_violations=compliance_violations,
        total_validations=total_validations,
        approved_trades=approved_trades,
        rejected_trades=rejected_trades,
        client_distribution=client_dist,
        category_allocation=category_allocation,
        performance_series=perf_series,
        recent_activity=recent_activity,
        agent_statuses=agent_statuses,
    )
    _DASHBOARD_CACHE = (now, summary_out)
    return summary_out


@router.get("/clients", response_model=PaginatedClientsOut, tags=["Clients"])
def list_clients(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = None,
    risk_profile: Optional[str] = None,
    min_value: Optional[float] = None,
    db: Session = Depends(get_db),
) -> PaginatedClientsOut:
    query = db.query(Client).join(Portfolio, Client.id == Portfolio.client_id)
    if search:
        like = f"%{search.strip()}%"
        query = query.filter((Client.name.ilike(like)) | (Client.id.ilike(like)))
    if risk_profile and risk_profile != "all":
        query = query.filter(Client.risk_profile == risk_profile)
    if min_value is not None:
        query = query.filter(Portfolio.total_value >= min_value)

    total = query.count()
    items = (
        query.order_by(Client.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return PaginatedClientsOut(
        items=[_build_client_summary(c) for c in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/clients/{client_id}", response_model=ClientDetailOut, tags=["Clients"])
def get_client_detail(client_id: str, db: Session = Depends(get_db)) -> ClientDetailOut:
    client = db.query(Client).filter_by(id=client_id).first()
    if not client or not client.constraints or not client.portfolio:
        raise HTTPException(status_code=404, detail=f"Client '{client_id}' not found.")

    c = client.constraints
    holdings = (
        db.query(PortfolioHolding, Asset)
        .join(Asset, PortfolioHolding.asset_id == Asset.id)
        .filter(PortfolioHolding.client_id == client.id)
        .all()
    )
    summary = _build_client_summary(client)
    return ClientDetailOut(
        **summary.model_dump(),
        constraints=ClientConstraintOut(
            max_single_asset_pct=c.max_single_asset_pct,
            max_equity_pct=c.max_equity_pct,
            max_volatility=c.max_volatility,
            min_liquidity_pct=c.min_liquidity_pct,
            allowed_categories=[x.strip() for x in c.allowed_categories.split(",") if x.strip()],
            prohibited_assets=[x.strip() for x in c.prohibited_assets.split(",") if x.strip()],
        ),
        holdings=[
            HoldingOut(
                asset_id=a.id,
                ticker=a.ticker,
                name=a.name,
                category=a.category,
                quantity=h.quantity,
                avg_cost=h.avg_cost,
                market_price=h.market_price,
                market_value=h.market_value,
                weight=h.weight,
            )
            for h, a in holdings
        ],
    )


@router.get("/portfolios", response_model=List[PortfolioOut], tags=["Portfolios"])
def list_portfolios(
    limit: int = Query(50, ge=1, le=50),
    db: Session = Depends(get_db),
) -> List[PortfolioOut]:
    clients = (
        db.query(Client)
        .options(
            joinedload(Client.portfolio)
            .joinedload(Portfolio.holdings)
            .joinedload(PortfolioHolding.asset)
        )
        .order_by(Client.id.asc())
        .limit(limit)
        .all()
    )
    assets_by_ticker = {a.ticker: a for a in db.query(Asset).all()}
    out: List[PortfolioOut] = []
    for client in clients:
        port = client.portfolio
        if not port:
            continue
        cat_alloc: Dict[str, float] = {
            "equity": 0.0,
            "gov_bond": 0.0,
            "corp_bond": 0.0,
            "gold": 0.0,
            "liquid": round((port.cash_balance / max(port.total_value, 1e-6)) * 100.0, 2),
        }
        holdings_out: List[HoldingOut] = []
        for h in port.holdings:
            a = h.asset
            if not a:
                continue
            cat_alloc[a.category] = round(cat_alloc.get(a.category, 0.0) + h.weight * 100.0, 2)
            holdings_out.append(
                HoldingOut(
                    asset_id=a.id,
                    ticker=a.ticker,
                    name=a.name,
                    category=a.category,
                    quantity=h.quantity,
                    avg_cost=h.avg_cost,
                    market_price=h.market_price,
                    market_value=h.market_value,
                    weight=h.weight,
                )
            )
        tpl = PROFILE_TEMPLATES.get(client.risk_profile, PROFILE_TEMPLATES["moderate"])
        target_cat: Dict[str, float] = {"equity": 0.0, "gov_bond": 0.0, "corp_bond": 0.0, "gold": 0.0, "liquid": 0.0}
        for t, w in tpl["target_weights"].items():
            if t in assets_by_ticker:
                cat = assets_by_ticker[t].category
                target_cat[cat] = round(target_cat.get(cat, 0.0) + w * 100.0, 2)
        out.append(
            PortfolioOut(
                client_id=client.id,
                client_name=client.name,
                risk_profile=client.risk_profile,
                cash_balance=port.cash_balance,
                invested_value=port.invested_value,
                total_value=port.total_value,
                unrealized_return_pct=port.unrealized_return_pct,
                annualized_volatility=port.annualized_volatility,
                sharpe_ratio=port.sharpe_ratio,
                max_drawdown=port.max_drawdown,
                compliance_status=port.compliance_status,
                holdings=holdings_out,
                category_allocation=cat_alloc,
                target_allocation=target_cat,
            )
        )
    return out


@router.get("/portfolios/{client_id}", response_model=PortfolioOut, tags=["Portfolios"])
def get_portfolio(client_id: str, db: Session = Depends(get_db)) -> PortfolioOut:
    client = db.query(Client).filter_by(id=client_id).first()
    if not client or not client.portfolio:
        raise HTTPException(status_code=404, detail=f"Portfolio for '{client_id}' not found.")

    port = client.portfolio
    holdings_rows = (
        db.query(PortfolioHolding, Asset)
        .join(Asset, PortfolioHolding.asset_id == Asset.id)
        .filter(PortfolioHolding.portfolio_id == port.id)
        .all()
    )
    cat_alloc: Dict[str, float] = {
        "equity": 0.0,
        "gov_bond": 0.0,
        "corp_bond": 0.0,
        "gold": 0.0,
        "liquid": round((port.cash_balance / max(port.total_value, 1e-6)) * 100.0, 2),
    }
    holdings_out: List[HoldingOut] = []
    for h, a in holdings_rows:
        cat_alloc[a.category] = round(cat_alloc.get(a.category, 0.0) + h.weight * 100.0, 2)
        holdings_out.append(
            HoldingOut(
                asset_id=a.id,
                ticker=a.ticker,
                name=a.name,
                category=a.category,
                quantity=h.quantity,
                avg_cost=h.avg_cost,
                market_price=h.market_price,
                market_value=h.market_value,
                weight=h.weight,
            )
        )

    # Target allocation by category from profile template
    tpl = PROFILE_TEMPLATES.get(client.risk_profile, PROFILE_TEMPLATES["moderate"])
    assets_by_ticker = {a.ticker: a for a in db.query(Asset).all()}
    target_cat: Dict[str, float] = {"equity": 0.0, "gov_bond": 0.0, "corp_bond": 0.0, "gold": 0.0, "liquid": 0.0}
    for t, w in tpl["target_weights"].items():
        if t in assets_by_ticker:
            cat = assets_by_ticker[t].category
            target_cat[cat] = round(target_cat.get(cat, 0.0) + w * 100.0, 2)

    return PortfolioOut(
        client_id=client.id,
        client_name=client.name,
        risk_profile=client.risk_profile,
        cash_balance=port.cash_balance,
        invested_value=port.invested_value,
        total_value=port.total_value,
        unrealized_return_pct=port.unrealized_return_pct,
        annualized_volatility=port.annualized_volatility,
        sharpe_ratio=port.sharpe_ratio,
        max_drawdown=port.max_drawdown,
        compliance_status=port.compliance_status,
        holdings=holdings_out,
        category_allocation=cat_alloc,
        target_allocation=target_cat,
    )


@router.get("/agents/status", response_model=List[AgentExecutionOut], tags=["AI Agents"])
def get_agents_status(
    limit: int = Query(30, ge=1, le=100),
    db: Session = Depends(get_db),
) -> List[AgentExecutionOut]:
    rows = db.query(AgentExecution).order_by(AgentExecution.id.desc()).limit(limit).all()
    return [
        AgentExecutionOut(
            id=r.id,
            run_id=r.run_id,
            client_id=r.client_id,
            agent_name=r.agent_name,
            status=r.status,
            task_description=r.task_description,
            output_summary=r.output_summary,
            error_message=r.error_message,
            duration_ms=r.duration_ms,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/agents/run", tags=["AI Agents"])
def trigger_agent_workflow(req: AgentRunRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    state = run_multi_agent_workflow(
        db=db,
        client_id=req.client_id,
        scenario=req.scenario,
        execute_trades=req.execute_trades,
    )
    if state.get("error"):
        raise HTTPException(status_code=404, detail=state["error"])
    _invalidate_dashboard_cache()
    return {
        "run_id": state["run_id"],
        "client_id": state["client_id"],
        "regime": state["market_insights"]["regime"],
        "optimization": state["optimization_output"],
        "proposed_trades": state.get("proposed_trades", []),
        "risk_assessment": state.get("risk_assessment", {}),
        "compliance_results": state.get("compliance_results", []),
        "executed_trades": state.get("executed_trades", []),
        "monitoring_summary": state.get("monitoring_summary", {}),
        "monitoring_alerts": state.get("monitoring_alerts", []),
        "agent_logs": state.get("agent_logs", []),
    }


@router.get("/market/overview", tags=["Market Intelligence"])
def market_overview(
    scenario: str = Query("normal"),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    now = time.monotonic()
    cached = _MARKET_CACHE.get(scenario)
    if cached and (now - cached[0]) < _MARKET_CACHE_TTL_SEC:
        return cached[1]

    assets = db.query(Asset).order_by(Asset.id).all()
    if not assets:
        return {
            "scenario": scenario,
            "regime": "NORMAL",
            "assets": [],
            "price_history": [],
            "volatility_series": [],
            "forecasts": [],
            "synthetic_data_label": "SYNTHETIC CORRELATED MARKET DATA",
        }
    tickers = [a.ticker for a in assets]
    asset_meta = {a.ticker: {"name": a.name, "category": a.category} for a in assets}

    rows = (
        db.query(MarketPrice, Asset.ticker)
        .join(Asset, MarketPrice.asset_id == Asset.id)
        .filter(MarketPrice.scenario == scenario)
        .order_by(MarketPrice.price_date.asc())
        .all()
    )
    if rows:
        df = pd.DataFrame(
            [{"date": mp.price_date, "ticker": t, "price": mp.price} for mp, t in rows]
        ).pivot(index="date", columns="ticker", values="price").sort_index()
    else:
        dates, series = generate_correlated_market_series(seed=42, days=504, scenario=scenario)
        df = pd.DataFrame(
            {t: [p for p, _ in series[t]] for t in tickers if t in series},
            index=dates,
        )

    daily_rets = compute_daily_returns(df)
    exp_rets = compute_expected_annual_returns(daily_rets)
    cov = compute_covariance_matrix(daily_rets)
    regime = _classify_regime_ml(daily_rets)
    forecasts = forecast_asset_prices(df, asset_meta, horizon_days=21, scenario=scenario)

    asset_metrics = []
    for a in assets:
        latest_p = float(df[a.ticker].iloc[-1]) if a.ticker in df.columns else 100.0
        first_p = float(df[a.ticker].iloc[0]) if a.ticker in df.columns else 100.0
        hist_ret = ((latest_p - first_p) / max(first_p, 1e-6)) * 100.0
        asset_metrics.append({
            "ticker": a.ticker,
            "name": a.name,
            "category": a.category,
            "risk_tier": a.risk_tier,
            "latest_price": round(latest_p, 2),
            "two_year_return_pct": round(hist_ret, 2),
            "expected_annual_return_pct": round(float(exp_rets.get(a.ticker, a.expected_annual_return)) * 100, 2),
            "annual_volatility_pct": round(float(cov.loc[a.ticker, a.ticker] ** 0.5) * 100 if a.ticker in cov.index else a.annual_volatility * 100, 2),
            "liquidity_score": a.liquidity_score,
        })

    # Sample price series (every 10th day for clean charting)
    sampled = df.iloc[::10]
    price_history = []
    for dt, row in sampled.iterrows():
        pt: Dict[str, Any] = {"date": dt.isoformat()}
        for t in df.columns:
            pt[t] = round(float(row[t]), 2)
        price_history.append(pt)

    # Rolling 21-day annualized volatility trend (sampled every 10th day)
    roll_vol_eq = (daily_rets["EQ_US"].rolling(21).std() * np.sqrt(252.0) * 100.0) if "EQ_US" in daily_rets.columns else pd.Series(dtype=float)
    roll_vol_bond = (daily_rets["GOV_10Y"].rolling(21).std() * np.sqrt(252.0) * 100.0) if "GOV_10Y" in daily_rets.columns else pd.Series(dtype=float)
    roll_vol_mkt = daily_rets.mean(axis=1).rolling(21).std() * np.sqrt(252.0) * 100.0
    vol_df = pd.DataFrame({
        "market_vol": roll_vol_mkt,
        "equity_vol": roll_vol_eq,
        "bond_vol": roll_vol_bond,
    }).dropna().iloc[::10]
    volatility_series = [
        {
            "date": dt.isoformat(),
            "market_vol": round(float(r["market_vol"]), 2),
            "equity_vol": round(float(r["equity_vol"]), 2),
            "bond_vol": round(float(r["bond_vol"]), 2),
        }
        for dt, r in vol_df.iterrows()
    ]

    payload = {
        "scenario": scenario,
        "regime": regime,
        "assets": asset_metrics,
        "price_history": price_history,
        "volatility_series": volatility_series,
        "forecasts": forecasts,
        "synthetic_data_label": "SYNTHETIC CORRELATED MARKET DATA",
    }
    _MARKET_CACHE[scenario] = (now, payload)
    return payload


@router.get("/risk/overview", tags=["Risk Management"])
def risk_overview(db: Session = Depends(get_db)) -> Dict[str, Any]:
    clients = db.query(Client).order_by(Client.id.asc()).all()
    items = []
    alerts = []
    for c in clients:
        p = c.portfolio
        cons = c.constraints
        if not p or not cons:
            continue
        util_pct = round((p.annualized_volatility / max(cons.max_volatility, 1e-6)) * 100.0, 1)
        cash_pct = round((p.cash_balance / max(p.total_value, 1e-6)) * 100.0, 2)
        items.append({
            "client_id": c.id,
            "client_name": c.name,
            "risk_profile": c.risk_profile,
            "total_value": p.total_value,
            "volatility_pct": round(p.annualized_volatility * 100, 2),
            "max_volatility_pct": round(cons.max_volatility * 100, 2),
            "risk_utilization_pct": util_pct,
            "sharpe_ratio": p.sharpe_ratio,
            "max_drawdown_pct": round(p.max_drawdown * 100, 2),
            "cash_pct": cash_pct,
            "min_liquidity_pct": round(cons.min_liquidity_pct * 100, 2),
        })
        if util_pct >= 85.0:
            alerts.append({
                "client_id": c.id,
                "client_name": c.name,
                "severity": "WARNING" if util_pct < 100 else "CRITICAL",
                "message": f"Volatility utilization at {util_pct}% of ceiling ({cons.max_volatility:.1%}).",
            })

    avg_vol = sum(x["volatility_pct"] for x in items) / max(len(items), 1)
    avg_sharpe = sum(x["sharpe_ratio"] for x in items) / max(len(items), 1)
    worst_dd = min((x["max_drawdown_pct"] for x in items), default=0.0)
    return {
        "average_volatility_pct": round(avg_vol, 2),
        "average_sharpe_ratio": round(avg_sharpe, 2),
        "worst_drawdown_pct": round(worst_dd, 2),
        "high_utilization_alerts": alerts,
        "client_risk_metrics": items,
    }


@router.get("/compliance/summary", tags=["Compliance"])
def compliance_summary(db: Session = Depends(get_db)) -> Dict[str, Any]:
    rules = db.query(ComplianceRule).all()
    events = db.query(ComplianceEvent).order_by(ComplianceEvent.id.desc()).limit(50).all()
    total_validations = db.query(ComplianceEvent).count()
    approved_count = db.query(ComplianceEvent).filter_by(decision="APPROVED").count()
    rejected_count = db.query(ComplianceEvent).filter_by(decision="REJECTED").count()
    executed_unsuitable = (
        db.query(Trade)
        .filter(Trade.status == "EXECUTED", Trade.compliance_decision != "APPROVED")
        .count()
    )
    return {
        "total_validations": total_validations,
        "approved_trades": approved_count,
        "rejected_trades": rejected_count,
        "executed_unsuitable_trades": executed_unsuitable,
        "rules": [
            {
                "rule_code": r.rule_code,
                "name": r.name,
                "description": r.description,
                "severity": r.severity,
                "enabled": r.enabled,
            }
            for r in rules
        ],
        "recent_events": [
            {
                "id": e.id,
                "client_id": e.client_id,
                "trade_id": e.trade_id,
                "rule_code": e.rule_code,
                "decision": e.decision,
                "reason": e.reason,
                "created_at": e.created_at.isoformat(),
            }
            for e in events
        ],
    }


@router.post("/compliance/validate", response_model=TradeValidationResponse, tags=["Compliance"])
def validate_proposed_trade(
    req: TradeValidationRequest,
    db: Session = Depends(get_db),
) -> TradeValidationResponse:
    if req.execute_if_approved:
        decision, trade_obj = execute_trade_with_gate(
            db=db,
            client_id=req.client_id,
            ticker=req.ticker,
            side=req.side,
            quantity=req.quantity,
            idempotency_key=req.idempotency_key,
            actor="ComplianceTestConsole",
        )
        _invalidate_dashboard_cache()
        return TradeValidationResponse(
            approved=decision.approved,
            decision="APPROVED" if decision.approved else "REJECTED",
            client_id=decision.client_id,
            ticker=decision.ticker,
            side=decision.side,
            quantity=decision.quantity,
            estimated_price=decision.estimated_price,
            gross_amount=decision.gross_amount,
            transaction_cost=decision.transaction_cost,
            net_amount=decision.net_amount,
            rejection_reasons=decision.rejection_reasons,
            rule_checks=[
                RuleCheckResult(rule_code=rc.rule_code, passed=rc.passed, message=rc.message)
                for rc in decision.rule_checks
            ],
            executed=bool(trade_obj and trade_obj.status == "EXECUTED"),
            trade_id=trade_obj.id if trade_obj else None,
        )

    decision = validate_trade(
        db=db,
        client_id=req.client_id,
        ticker=req.ticker,
        side=req.side,
        quantity=req.quantity,
        idempotency_key=req.idempotency_key,
    )
    return TradeValidationResponse(
        approved=decision.approved,
        decision="APPROVED" if decision.approved else "REJECTED",
        client_id=decision.client_id,
        ticker=decision.ticker,
        side=decision.side,
        quantity=decision.quantity,
        estimated_price=decision.estimated_price,
        gross_amount=decision.gross_amount,
        transaction_cost=decision.transaction_cost,
        net_amount=decision.net_amount,
        rejection_reasons=decision.rejection_reasons,
        rule_checks=[
            RuleCheckResult(rule_code=rc.rule_code, passed=rc.passed, message=rc.message)
            for rc in decision.rule_checks
        ],
        executed=False,
        trade_id=None,
    )


@router.get("/compliance/audit-logs", response_model=List[AuditLogOut], tags=["Compliance"])
def get_audit_logs(
    limit: int = Query(100, ge=1, le=500),
    client_id: Optional[str] = None,
    db: Session = Depends(get_db),
) -> List[AuditLogOut]:
    query = db.query(AuditLog)
    if client_id:
        query = query.filter(AuditLog.client_id == client_id)
    rows = query.order_by(AuditLog.id.desc()).limit(limit).all()
    return [
        AuditLogOut(
            id=r.id,
            event_type=r.event_type,
            client_id=r.client_id,
            actor=r.actor,
            action=r.action,
            outcome=r.outcome,
            payload_hash=r.payload_hash,
            previous_hash=r.previous_hash,
            details=r.details,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.get("/transactions", response_model=List[TradeOut], tags=["Transactions"])
def list_transactions(
    limit: int = Query(100, ge=1, le=500),
    client_id: Optional[str] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
) -> List[TradeOut]:
    query = db.query(Trade, Asset).join(Asset, Trade.asset_id == Asset.id)
    if client_id:
        query = query.filter(Trade.client_id == client_id)
    if status and status != "ALL":
        query = query.filter(Trade.status == status)
    rows = query.order_by(Trade.created_at.desc()).limit(limit).all()
    return [
        TradeOut(
            id=t.id,
            idempotency_key=t.idempotency_key,
            client_id=t.client_id,
            ticker=a.ticker,
            asset_name=a.name,
            side=t.side,
            quantity=t.quantity,
            price=t.price,
            gross_amount=t.gross_amount,
            transaction_cost=t.transaction_cost,
            net_amount=t.net_amount,
            status=t.status,
            compliance_decision=t.compliance_decision,
            rejection_reason=t.rejection_reason,
            simulation_id=t.simulation_id,
            created_at=t.created_at,
        )
        for t, a in rows
    ]


@router.post("/simulation/run", response_model=SimulationOut, tags=["Simulation"])
def trigger_simulation(
    req: SimulationRunRequest,
    db: Session = Depends(get_db),
) -> SimulationOut:
    sim = run_simulation(
        db=db,
        scenario=req.scenario,
        seed=req.seed,
        months=req.months,
        num_clients=req.num_clients,
    )
    _invalidate_dashboard_cache()
    return SimulationOut(
        id=sim.id,
        scenario=sim.scenario,
        seed=sim.seed,
        months=sim.months,
        num_clients=sim.num_clients,
        status=sim.status,
        total_trades_executed=sim.total_trades_executed,
        total_trades_rejected=sim.total_trades_rejected,
        compliance_violations=sim.compliance_violations,
        initial_aum=sim.initial_aum,
        final_aum=sim.final_aum,
        duration_seconds=sim.duration_seconds,
        created_at=sim.created_at,
    )


@router.get("/simulations", response_model=List[SimulationOut], tags=["Simulation"])
def list_simulations(db: Session = Depends(get_db)) -> List[SimulationOut]:
    sims = db.query(Simulation).order_by(Simulation.created_at.desc()).limit(20).all()
    return [
        SimulationOut(
            id=s.id,
            scenario=s.scenario,
            seed=s.seed,
            months=s.months,
            num_clients=s.num_clients,
            status=s.status,
            total_trades_executed=s.total_trades_executed,
            total_trades_rejected=s.total_trades_rejected,
            compliance_violations=s.compliance_violations,
            initial_aum=s.initial_aum,
            final_aum=s.final_aum,
            duration_seconds=s.duration_seconds,
            created_at=s.created_at,
        )
        for s in sims
    ]


@router.get("/simulation/{simulation_id}", response_model=SimulationOut, tags=["Simulation"])
def get_simulation(simulation_id: str, db: Session = Depends(get_db)) -> SimulationOut:
    s = db.query(Simulation).filter_by(id=simulation_id).first()
    if not s:
        raise HTTPException(status_code=404, detail=f"Simulation '{simulation_id}' not found.")
    return SimulationOut(
        id=s.id,
        scenario=s.scenario,
        seed=s.seed,
        months=s.months,
        num_clients=s.num_clients,
        status=s.status,
        total_trades_executed=s.total_trades_executed,
        total_trades_rejected=s.total_trades_rejected,
        compliance_violations=s.compliance_violations,
        initial_aum=s.initial_aum,
        final_aum=s.final_aum,
        duration_seconds=s.duration_seconds,
        created_at=s.created_at,
    )


@router.get("/simulation/{simulation_id}/results", response_model=List[SimulationMonthOut], tags=["Simulation"])
def get_simulation_results(simulation_id: str, db: Session = Depends(get_db)) -> List[SimulationMonthOut]:
    s = db.query(Simulation).filter_by(id=simulation_id).first()
    if not s:
        raise HTTPException(status_code=404, detail=f"Simulation '{simulation_id}' not found.")
    rows = (
        db.query(SimulationResult)
        .filter_by(simulation_id=simulation_id)
        .order_by(SimulationResult.month.asc())
        .all()
    )
    return [
        SimulationMonthOut(
            month=r.month,
            total_aum=r.total_aum,
            monthly_return_pct=r.monthly_return_pct,
            cumulative_return_pct=r.cumulative_return_pct,
            portfolio_volatility=r.portfolio_volatility,
            sharpe_ratio=r.sharpe_ratio,
            max_drawdown=r.max_drawdown,
            trades_executed=r.trades_executed,
            trades_rejected=r.trades_rejected,
            regime=r.regime,
        )
        for r in rows
    ]


@router.get("/reports/performance", tags=["Reports"])
def performance_report(db: Session = Depends(get_db)) -> Dict[str, Any]:
    clients = db.query(Client).all()
    by_profile: Dict[str, List[Portfolio]] = {"conservative": [], "moderate": [], "aggressive": []}
    for c in clients:
        if c.portfolio:
            by_profile.setdefault(c.risk_profile, []).append(c.portfolio)

    summary = {}
    for prof, ports in by_profile.items():
        cnt = max(len(ports), 1)
        summary[prof] = {
            "count": len(ports),
            "total_aum": round(sum(p.total_value for p in ports), 2),
            "avg_return_pct": round(sum(p.unrealized_return_pct for p in ports) / cnt, 2),
            "avg_volatility_pct": round(sum(p.annualized_volatility * 100.0 for p in ports) / cnt, 2),
            "avg_sharpe": round(sum(p.sharpe_ratio for p in ports) / cnt, 2),
        }

    recent_sims = db.query(Simulation).order_by(Simulation.created_at.desc()).limit(5).all()
    sim_summaries = [
        {
            "id": s.id,
            "scenario": s.scenario,
            "months": s.months,
            "initial_aum": s.initial_aum,
            "final_aum": s.final_aum,
            "return_pct": round(((s.final_aum - s.initial_aum) / max(s.initial_aum, 1e-6)) * 100.0, 2),
            "trades_executed": s.total_trades_executed,
            "trades_rejected": s.total_trades_rejected,
        }
        for s in recent_sims
    ]
    return {
        "total_clients": len(clients),
        "profile_performance": summary,
        "recent_simulations": sim_summaries,
        "synthetic_data_label": "SYNTHETIC SIMULATION REPORT",
    }


@router.get("/reports/compliance", tags=["Reports"])
def compliance_report(db: Session = Depends(get_db)) -> Dict[str, Any]:
    total_trades = db.query(Trade).count()
    executed = db.query(Trade).filter_by(status="EXECUTED").count()
    rejected = db.query(Trade).filter_by(status="REJECTED").count()
    breaches = (
        db.query(Trade)
        .filter(Trade.status == "EXECUTED", Trade.compliance_decision != "APPROVED")
        .count()
    )
    audit_count = db.query(AuditLog).count()
    return {
        "total_trades_evaluated": total_trades,
        "executed_trades": executed,
        "rejected_trades": rejected,
        "compliance_breaches": breaches,
        "audit_log_entries": audit_count,
    }


def _compute_initials(name: str) -> str:
    parts = [p for p in name.strip().split() if p]
    if not parts:
        return "A"
    if len(parts) == 1:
        return parts[0][0].upper()
    return f"{parts[0][0]}{parts[-1][0]}".upper()


def _get_or_create_profile(db: Session, user_key: str) -> UserProfile:
    clean_key = (user_key or "default").strip() or "default"
    prof = db.query(UserProfile).filter_by(user_key=clean_key).first()
    if not prof:
        prof = UserProfile(user_key=clean_key, display_name="Admin", role_title="Portfolio Ops")
        db.add(prof)
        db.commit()
        db.refresh(prof)
    return prof


@router.get("/profile", response_model=UserProfileOut, tags=["Profile"])
def get_user_profile(
    x_user_key: str = Header(default="default", alias="X-User-Key"),
    db: Session = Depends(get_db),
) -> UserProfileOut:
    prof = _get_or_create_profile(db, x_user_key)
    return UserProfileOut(
        user_key=prof.user_key,
        display_name=prof.display_name,
        role_title=prof.role_title,
        initials=_compute_initials(prof.display_name),
        updated_at=prof.updated_at,
    )


@router.put("/profile", response_model=UserProfileOut, tags=["Profile"])
def update_user_profile(
    req: UserProfileUpdate,
    x_user_key: str = Header(default="default", alias="X-User-Key"),
    db: Session = Depends(get_db),
) -> UserProfileOut:
    trimmed_name = req.display_name.strip()
    if not trimmed_name:
        raise HTTPException(status_code=422, detail="Full Name cannot be empty.")

    prof = _get_or_create_profile(db, x_user_key)
    old_name = prof.display_name
    prof.display_name = trimmed_name
    if req.role_title is not None and req.role_title.strip():
        prof.role_title = req.role_title.strip()

    append_audit_log(
        db,
        event_type="PROFILE_UPDATED",
        client_id=None,
        actor=trimmed_name,
        action="UPDATE_USER_PROFILE",
        outcome="SUCCESS",
        details_dict={"user_key": prof.user_key, "old_name": old_name, "new_name": trimmed_name},
    )
    db.commit()
    db.refresh(prof)
    return UserProfileOut(
        user_key=prof.user_key,
        display_name=prof.display_name,
        role_title=prof.role_title,
        initials=_compute_initials(prof.display_name),
        updated_at=prof.updated_at,
    )
