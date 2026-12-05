"""Comprehensive tests for all 6 AI agents, LangGraph orchestration, KMeans regimes, and Ridge forecasting."""

import pandas as pd

from wealthpilot.agents.graph import _classify_regime_ml, run_multi_agent_workflow
from wealthpilot.database.seed import ASSET_UNIVERSE, generate_correlated_market_series
from wealthpilot.finance.forecasting import forecast_asset_prices
from wealthpilot.finance.metrics import compute_daily_returns
from wealthpilot.models.orm import AgentExecution


def test_langgraph_workflow_all_three_risk_profiles(db_session):
    for cid, expected_profile in [
        ("WP-C001", "conservative"),
        ("WP-C020", "moderate"),
        ("WP-C041", "aggressive"),
    ]:
        state = run_multi_agent_workflow(
            db=db_session,
            client_id=cid,
            scenario="normal",
            execute_trades=False,
        )
        assert state.get("error") is None
        assert state["client_profile"]["client_id"] == cid
        assert state["client_profile"]["risk_profile"] == expected_profile

        logs = state["agent_logs"]
        assert len(logs) == 6
        expected_agents = [
            "ClientProfilingAgent",
            "MarketIntelligenceAgent",
            "PortfolioOptimizationAgent",
            "RiskManagementAgent",
            "ComplianceAgent",
            "PortfolioMonitoringAgent",
        ]
        assert [l["agent_name"] for l in logs] == expected_agents
        for entry in logs:
            assert entry["status"] == "COMPLETED"
            assert entry["input_summary"]
            assert entry["output_summary"]
            assert entry["duration_ms"] >= 0.0
            assert entry["error_details"] is None
            assert entry["next_node"]

        # Optimization invariants
        weights = state["optimization_output"]["weights"]
        assert abs(sum(weights.values()) - 1.0) < 1e-3
        assert all(w >= -1e-6 for w in weights.values())

        # Risk assessment & monitoring summary populated from real state
        assert "expected_volatility" in state["risk_assessment"]
        assert state["monitoring_summary"]["client_id"] == cid
        assert state["monitoring_summary"]["total_value"] > 0


def test_langgraph_invalid_client_persists_failed_log(db_session):
    state = run_multi_agent_workflow(
        db=db_session,
        client_id="WP-INVALID",
        scenario="normal",
        execute_trades=False,
    )
    assert state.get("error") is not None
    assert len(state["agent_logs"]) == 1
    assert state["agent_logs"][0]["status"] == "FAILED"
    assert state["agent_logs"][0]["error_details"] is not None

    persisted = db_session.query(AgentExecution).filter_by(run_id=state["run_id"]).all()
    assert len(persisted) == 1
    assert persisted[0].status == "FAILED"


def test_kmeans_regime_and_forecasting_across_scenarios():
    tickers = [a["ticker"] for a in ASSET_UNIVERSE]
    meta = {a["ticker"]: {"name": a.get("name", a["ticker"]), "category": a["category"]} for a in ASSET_UNIVERSE}

    for scen in [
        "normal",
        "bull",
        "bear",
        "high_volatility",
        "rate_shock",
        "credit_deterioration",
        "liquidity_stress",
        "correlated_decline",
    ]:
        dates, series = generate_correlated_market_series(seed=42, days=504, scenario=scen)
        df_p = pd.DataFrame({t: [p for p, _ in series[t]] for t in tickers}, index=dates)
        rets = compute_daily_returns(df_p)
        regime = _classify_regime_ml(rets)
        assert regime in {"NORMAL", "BULL", "BEAR", "HIGH_VOLATILITY"}

        forecasts = forecast_asset_prices(df_p, meta, horizon_days=21, scenario=scen)
        assert len(forecasts) == len(tickers)
        for f in forecasts:
            assert f["lower_bound_price"] <= f["predicted_price"] <= f["upper_bound_price"]
            assert f["rmse_pct"] >= 0.0
            assert 0.0 <= f["directional_accuracy_pct"] <= 100.0
            assert "SYNTHETIC_MARKET_DATA" in f["data_source"]


def test_market_and_reports_api_endpoints(api_client):
    r_mkt = api_client.get("/api/market/overview?scenario=bear")
    assert r_mkt.status_code == 200
    body = r_mkt.json()
    assert body["scenario"] == "bear"
    assert len(body["assets"]) == 8
    assert len(body["forecasts"]) == 8
    assert len(body["volatility_series"]) > 0

    r_perf = api_client.get("/api/reports/performance")
    assert r_perf.status_code == 200
    assert "conservative" in r_perf.json()["profile_performance"]

    r_comp = api_client.get("/api/reports/compliance")
    assert r_comp.status_code == 200
    assert r_comp.json()["compliance_breaches"] == 0
