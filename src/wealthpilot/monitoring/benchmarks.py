"""Empirical performance benchmarking suite for WealthPilot AI."""

import statistics
import time
from typing import Dict, List

import numpy as np
import pandas as pd

from wealthpilot.compliance.engine import validate_trade
from wealthpilot.database.seed import ASSET_UNIVERSE, generate_correlated_market_series, seed_database
from wealthpilot.database.session import SessionLocal, init_db
from wealthpilot.finance.metrics import (
    compute_covariance_matrix,
    compute_daily_returns,
    compute_expected_annual_returns,
)
from wealthpilot.finance.optimizer import optimize_portfolio
from wealthpilot.simulation.engine import run_simulation
from wealthpilot.agents.graph import run_multi_agent_workflow


def _percentiles_ms(samples_ms: List[float]) -> Dict[str, float]:
    s = sorted(samples_ms)
    n = len(s)
    return {
        "p50_ms": round(statistics.median(s), 3),
        "p95_ms": round(s[min(int(n * 0.95), n - 1)], 3),
        "p99_ms": round(s[min(int(n * 0.99), n - 1)], 3),
        "mean_ms": round(statistics.mean(s), 3),
    }


def run_benchmarks() -> Dict[str, object]:
    """Measure actual latencies across optimization, compliance, agents, and simulation."""
    init_db()
    db = SessionLocal()
    try:
        seed_database(db, seed=42)

        # 1. Client retrieval latency
        client_latencies = []
        from wealthpilot.models.orm import Client
        for _ in range(30):
            t0 = time.perf_counter()
            _ = db.query(Client).all()
            client_latencies.append((time.perf_counter() - t0) * 1000)

        # 2. Portfolio optimization latency
        dates, series = generate_correlated_market_series(seed=42, days=252, scenario="normal")
        tickers = [a["ticker"] for a in ASSET_UNIVERSE]
        cats = {a["ticker"]: a["category"] for a in ASSET_UNIVERSE}
        df_p = pd.DataFrame({t: [p for p, _ in series[t]] for t in tickers}, index=pd.to_datetime(dates))
        rets = compute_daily_returns(df_p)
        exp_r = compute_expected_annual_returns(rets)
        cov = compute_covariance_matrix(rets)

        opt_latencies = []
        for _ in range(20):
            t0 = time.perf_counter()
            optimize_portfolio(
                tickers=tickers,
                categories=cats,
                expected_returns=exp_r,
                cov_matrix=cov,
                risk_profile="moderate",
                max_single_asset_pct=0.40,
                max_equity_pct=0.65,
                max_volatility=0.14,
                min_liquidity_pct=0.10,
                allowed_categories=["equity", "gov_bond", "corp_bond", "gold", "liquid"],
                prohibited_assets=[],
            )
            opt_latencies.append((time.perf_counter() - t0) * 1000)

        # 3. Compliance validation latency
        comp_latencies = []
        for i in range(50):
            cid = f"WP-C{(i % 50) + 1:03d}"
            t0 = time.perf_counter()
            validate_trade(db, cid, "EQ_US", "BUY", 10.0)
            comp_latencies.append((time.perf_counter() - t0) * 1000)

        # 4. LangGraph agent workflow latency
        agent_latencies = []
        for i in range(5):
            cid = f"WP-C{i + 1:03d}"
            t0 = time.perf_counter()
            run_multi_agent_workflow(db, client_id=cid, scenario="normal", execute_trades=False)
            agent_latencies.append((time.perf_counter() - t0) * 1000)

        # 5. 24-month 50-client simulation execution time
        t0 = time.perf_counter()
        sim = run_simulation(db, scenario="normal", seed=99, months=24, num_clients=50)
        sim_sec = round(time.perf_counter() - t0, 3)

        report = {
            "client_retrieval_50": _percentiles_ms(client_latencies),
            "portfolio_optimization": _percentiles_ms(opt_latencies),
            "compliance_validation": _percentiles_ms(comp_latencies),
            "langgraph_agent_workflow": _percentiles_ms(agent_latencies),
            "simulation_24m_50clients_sec": sim_sec,
            "simulation_trades_executed": sim.total_trades_executed,
            "simulation_trades_rejected": sim.total_trades_rejected,
        }
        return report
    finally:
        db.close()


if __name__ == "__main__":
    import json
    results = run_benchmarks()
    print(json.dumps(results, indent=2))
