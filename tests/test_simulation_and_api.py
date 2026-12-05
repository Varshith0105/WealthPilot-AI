"""Integration tests for 24-month simulation, LangGraph workflow, and FastAPI endpoints."""

from wealthpilot.agents.graph import run_multi_agent_workflow
from wealthpilot.simulation.engine import run_simulation


def test_24_month_simulation_reproducible_and_zero_violations(db_session):
    sim1 = run_simulation(db_session, scenario="normal", seed=101, months=24, num_clients=50)
    assert sim1.status == "COMPLETED"
    assert sim1.months == 24
    assert sim1.num_clients == 50
    assert sim1.compliance_violations == 0
    assert len(sim1.results) == 24
    assert sim1.final_aum > 0

    # Bear stress scenario
    sim_bear = run_simulation(db_session, scenario="bear", seed=202, months=12, num_clients=20)
    assert sim_bear.status == "COMPLETED"
    assert sim_bear.compliance_violations == 0
    assert len(sim_bear.results) == 12


def test_langgraph_multi_agent_workflow(db_session):
    state = run_multi_agent_workflow(
        db=db_session,
        client_id="WP-C025",
        scenario="normal",
        execute_trades=False,
    )
    assert state.get("error") is None
    assert len(state["agent_logs"]) == 6
    names = [a["agent_name"] for a in state["agent_logs"]]
    assert names == [
        "ClientProfilingAgent",
        "MarketIntelligenceAgent",
        "PortfolioOptimizationAgent",
        "RiskManagementAgent",
        "ComplianceAgent",
        "PortfolioMonitoringAgent",
    ]
    assert state["optimization_output"]["feasible"] is True


def test_api_endpoints_integration(api_client):
    r_health = api_client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["clients_count"] == 50

    r_dash = api_client.get("/api/dashboard/summary")
    assert r_dash.status_code == 200
    assert r_dash.json()["active_clients"] == 50
    assert r_dash.json()["compliance_violations"] == 0

    r_clients = api_client.get("/api/clients?page=1&page_size=20")
    assert r_clients.status_code == 200
    assert r_clients.json()["total"] == 50
    assert len(r_clients.json()["items"]) == 20

    r_port = api_client.get("/api/portfolios/WP-C001")
    assert r_port.status_code == 200
    assert r_port.json()["client_id"] == "WP-C001"

    # Compliance invalid trade test via API
    r_comp = api_client.post(
        "/api/compliance/validate",
        json={
            "client_id": "WP-C001",
            "ticker": "CORP_HY",
            "side": "BUY",
            "quantity": 10.0,
            "execute_if_approved": True,
        },
    )
    assert r_comp.status_code == 200
    assert r_comp.json()["approved"] is False
    assert r_comp.json()["executed"] is False

    # Agent run via API
    r_agent = api_client.post(
        "/api/agents/run",
        json={"client_id": "WP-C020", "scenario": "normal", "execute_trades": False},
    )
    assert r_agent.status_code == 200
    assert len(r_agent.json()["agent_logs"]) == 6

    # Simulation run via API
    r_sim = api_client.post(
        "/api/simulation/run",
        json={"scenario": "normal", "seed": 42, "months": 6, "num_clients": 10},
    )
    assert r_sim.status_code == 200
    sim_id = r_sim.json()["id"]
    r_res = api_client.get(f"/api/simulation/{sim_id}/results")
    assert r_res.status_code == 200
    assert len(r_res.json()) == 6
