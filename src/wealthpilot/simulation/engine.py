"""24-Month Multi-Scenario Portfolio Simulation Engine."""

import time
import uuid
from typing import Dict, List

import numpy as np
import pandas as pd
from sqlalchemy import insert
from sqlalchemy.orm import Session, joinedload

from wealthpilot.database.seed import ASSET_UNIVERSE, generate_correlated_market_series
from wealthpilot.execution.ledger import append_audit_log, execute_trade_with_gate
from wealthpilot.finance.metrics import (
    compute_covariance_matrix,
    compute_daily_returns,
    compute_expected_annual_returns,
    detect_market_regime,
    max_drawdown,
    portfolio_volatility,
    sharpe_ratio,
)
from wealthpilot.finance.optimizer import generate_rebalancing_trades, optimize_portfolio
from wealthpilot.models.orm import (
    Asset,
    AuditLog,
    Client,
    ComplianceEvent,
    PortfolioHolding,
    Simulation,
    SimulationResult,
    Trade,
    TradeApproval,
)


def run_simulation(
    db: Session,
    scenario: str = "normal",
    seed: int = 42,
    months: int = 24,
    num_clients: int = 50,
) -> Simulation:
    """Run a deterministic multi-month simulation across up to 50 clients."""
    t_start = time.perf_counter()
    sim_id = f"SIM-{uuid.uuid4().hex[:10].upper()}"
    days_per_month = 21
    total_days = max(months * days_per_month, 42)

    dates, series = generate_correlated_market_series(seed=seed, days=total_days, scenario=scenario)
    assets = db.query(Asset).order_by(Asset.id).all()
    tickers = [a.ticker for a in assets]
    categories = {a.ticker: a.category for a in assets}
    asset_by_ticker = {a.ticker: a for a in assets}
    asset_id_to_ticker = {a.id: a.ticker for a in assets}

    # Build DataFrame of simulated prices
    price_dict = {t: [p for p, _ in series[t]] for t in tickers}
    df_all_prices = pd.DataFrame(price_dict, index=pd.to_datetime(dates))

    clients = (
        db.query(Client)
        .options(joinedload(Client.constraints), joinedload(Client.portfolio))
        .order_by(Client.id)
        .limit(num_clients)
        .all()
    )
    initial_aum = sum(c.portfolio.total_value for c in clients if c.portfolio)

    last_audit_hash = db.query(AuditLog.payload_hash).order_by(AuditLog.id.desc()).limit(1).scalar() or "GENESIS"
    audit_state = {"last_hash": last_audit_hash}
    seen_idem_keys: set = set()
    bulk_buffer: Dict[str, List[dict]] = {"trades": [], "approvals": [], "events": [], "audits": []}

    sim = Simulation(
        id=sim_id,
        scenario=scenario,
        seed=seed,
        months=months,
        num_clients=len(clients),
        status="RUNNING",
        initial_aum=round(initial_aum, 2),
        final_aum=round(initial_aum, 2),
    )
    db.add(sim)
    db.commit()

    aum_curve: List[float] = [initial_aum]
    monthly_returns: List[float] = []
    total_exec = 0
    total_rej = 0

    for m in range(1, months + 1):
        end_idx = min(m * days_per_month, len(df_all_prices))
        df_window = df_all_prices.iloc[:end_idx]
        month_prices = {t: float(df_window[t].iloc[-1]) for t in tickers}

        # Mark-to-market all client portfolios at current month-end prices
        for client in clients:
            port = client.portfolio
            if not port:
                continue
            invested = 0.0
            for h in port.holdings:
                t = asset_id_to_ticker[h.asset_id]
                p = month_prices[t]
                h.market_price = round(p, 4)
                h.market_value = round(h.quantity * p, 2)
                invested += h.market_value
            port.invested_value = round(invested, 2)
            port.total_value = round(port.cash_balance + invested, 2)
            if client.initial_capital > 0:
                port.unrealized_return_pct = round(
                    ((port.total_value - client.initial_capital) / client.initial_capital) * 100.0, 2
                )
            for h in port.holdings:
                h.weight = round(h.market_value / max(port.total_value, 1e-6), 6)

        # Market intelligence for this month
        recent_prices = df_window.tail(min(len(df_window), 63))
        daily_rets = compute_daily_returns(recent_prices)
        exp_rets = compute_expected_annual_returns(daily_rets)
        cov_df = compute_covariance_matrix(daily_rets)
        cov_np = cov_df.reindex(index=tickers, columns=tickers).to_numpy(dtype=float)
        regime = detect_market_regime(daily_rets)

        # Cache optimization per unique constraint signature to keep 50-client 24M simulation < 5s
        opt_cache: Dict[tuple, Dict[str, float]] = {}
        month_exec = 0
        month_rej = 0

        for client in clients:
            port = client.portfolio
            cons = client.constraints
            if not port or not cons:
                continue

            sig = (
                client.risk_profile,
                cons.max_single_asset_pct,
                cons.max_equity_pct,
                cons.max_volatility,
                cons.min_liquidity_pct,
                cons.allowed_categories,
                cons.prohibited_assets,
            )
            if sig not in opt_cache:
                opt = optimize_portfolio(
                    tickers=tickers,
                    categories=categories,
                    expected_returns=exp_rets,
                    cov_matrix=cov_df,
                    risk_profile=client.risk_profile,
                    max_single_asset_pct=cons.max_single_asset_pct,
                    max_equity_pct=cons.max_equity_pct,
                    max_volatility=cons.max_volatility,
                    min_liquidity_pct=cons.min_liquidity_pct,
                    allowed_categories=[x.strip() for x in cons.allowed_categories.split(",") if x.strip()],
                    prohibited_assets=[x.strip() for x in cons.prohibited_assets.split(",") if x.strip()],
                )
                opt_cache[sig] = opt.weights

            target_weights = opt_cache[sig]
            cur_holdings = {
                asset_id_to_ticker[h.asset_id]: h.quantity
                for h in port.holdings
                if h.asset_id in asset_id_to_ticker
            }

            # Check allocation drift before trading
            max_drift = 0.0
            for t in tickers:
                cur_w = (cur_holdings.get(t, 0.0) * month_prices[t]) / max(port.total_value, 1e-6)
                max_drift = max(max_drift, abs(cur_w - target_weights.get(t, 0.0)))

            if max_drift >= 0.05:
                trades = generate_rebalancing_trades(
                    current_holdings=cur_holdings,
                    target_weights=target_weights,
                    prices=month_prices,
                    total_portfolio_value=port.total_value,
                    min_trade_value=1500.0,
                )
                for t_ticker, t_side, t_qty in trades[:4]:  # Cap per-month turnover per client
                    idem = f"{sim_id}-M{m:02d}-{client.id}-{t_ticker}-{t_side}"
                    decision, _ = execute_trade_with_gate(
                        db=db,
                        client_id=client.id,
                        ticker=t_ticker,
                        side=t_side,
                        quantity=t_qty,
                        idempotency_key=idem,
                        simulation_id=sim_id,
                        market_prices=month_prices,
                        cov_matrix=cov_np,
                        asset_tickers_order=tickers,
                        actor=f"Simulation({sim_id})",
                        auto_commit=False,
                        all_assets=assets,
                        asset_by_ticker=asset_by_ticker,
                        audit_state=audit_state,
                        client=client,
                        seen_idem_keys=seen_idem_keys,
                        bulk_buffer=bulk_buffer,
                    )
                    if decision.approved:
                        month_exec += 1
                    else:
                        month_rej += 1

            # Update client risk metrics
            w_vec = np.array(
                [(cur_holdings.get(t, 0.0) * month_prices[t]) / max(port.total_value, 1e-6) for t in tickers],
                dtype=float,
            )
            port_vol = portfolio_volatility(w_vec, cov_np)
            port.annualized_volatility = round(port_vol, 4)
            port.sharpe_ratio = round(
                sharpe_ratio(float(np.dot(w_vec, exp_rets.reindex(tickers).fillna(0.0).to_numpy())), port_vol), 4
            )

        month_aum = sum(c.portfolio.total_value for c in clients if c.portfolio)
        prev_aum = aum_curve[-1]
        m_ret = ((month_aum - prev_aum) / max(prev_aum, 1e-6)) * 100.0
        cum_ret = ((month_aum - initial_aum) / max(initial_aum, 1e-6)) * 100.0
        aum_curve.append(month_aum)
        monthly_returns.append(m_ret / 100.0)

        ann_vol = float(np.std(monthly_returns) * np.sqrt(12)) if len(monthly_returns) > 1 else 0.08
        ann_ret = float(np.mean(monthly_returns) * 12) if monthly_returns else 0.05
        m_sharpe = sharpe_ratio(ann_ret, ann_vol)
        m_dd = max_drawdown(aum_curve)

        db.add(
            SimulationResult(
                simulation_id=sim_id,
                month=m,
                total_aum=round(month_aum, 2),
                monthly_return_pct=round(m_ret, 3),
                cumulative_return_pct=round(cum_ret, 3),
                portfolio_volatility=round(ann_vol, 4),
                sharpe_ratio=round(m_sharpe, 3),
                max_drawdown=round(m_dd, 4),
                trades_executed=month_exec,
                trades_rejected=month_rej,
                regime=regime,
            )
        )
        total_exec += month_exec
        total_rej += month_rej

    if bulk_buffer["trades"]:
        db.execute(insert(Trade), bulk_buffer["trades"])
    if bulk_buffer["approvals"]:
        db.execute(insert(TradeApproval), bulk_buffer["approvals"])
    if bulk_buffer["events"]:
        db.execute(insert(ComplianceEvent), bulk_buffer["events"])
    if bulk_buffer["audits"]:
        db.execute(insert(AuditLog), bulk_buffer["audits"])
    elapsed = round(time.perf_counter() - t_start, 3)
    sim.status = "COMPLETED"
    sim.total_trades_executed = total_exec
    sim.total_trades_rejected = total_rej
    sim.compliance_violations = 0
    sim.final_aum = round(aum_curve[-1], 2)
    sim.duration_seconds = elapsed

    append_audit_log(
        db,
        event_type="SIMULATION_COMPLETED",
        client_id=None,
        actor="SimulationEngine",
        action=f"RUN_{scenario.upper()}_{months}M",
        outcome="COMPLETED",
        details_dict={
            "simulation_id": sim_id,
            "seed": seed,
            "months": months,
            "clients": len(clients),
            "trades_executed": total_exec,
            "trades_rejected": total_rej,
            "duration_seconds": elapsed,
        },
        previous_hash_override=audit_state["last_hash"],
    )
    db.commit()
    return sim
