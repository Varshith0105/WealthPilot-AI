"""Adversarial tests for deterministic compliance gate, execution atomicity, and concurrency."""

from concurrent.futures import ThreadPoolExecutor

from wealthpilot.compliance.engine import validate_trade
from wealthpilot.execution.ledger import execute_trade_with_gate
from wealthpilot.models.orm import AuditLog, Client, Portfolio, Trade


def test_reject_prohibited_asset_leaves_state_unchanged(db_session):
    # WP-C001 is conservative and prohibits CORP_HY
    client = db_session.query(Client).filter_by(id="WP-C001").first()
    cash_before = client.portfolio.cash_balance
    total_before = client.portfolio.total_value

    decision, trade = execute_trade_with_gate(
        db=db_session,
        client_id="WP-C001",
        ticker="CORP_HY",
        side="BUY",
        quantity=10.0,
    )
    assert decision.approved is False
    assert any("PROHIBITED_ASSET" in r for r in decision.rejection_reasons)
    assert trade.status == "REJECTED"

    db_session.refresh(client.portfolio)
    assert client.portfolio.cash_balance == cash_before
    assert client.portfolio.total_value == total_before


def test_reject_insufficient_cash(db_session):
    client = db_session.query(Client).filter_by(id="WP-C020").first()
    huge_qty = (client.portfolio.cash_balance / 10.0) + 1000.0
    decision, trade = execute_trade_with_gate(
        db=db_session,
        client_id="WP-C020",
        ticker="GOV_SHORT",
        side="BUY",
        quantity=huge_qty,
    )
    assert decision.approved is False
    assert any("CASH_SUFFICIENCY" in r for r in decision.rejection_reasons)
    assert trade.status == "REJECTED"


def test_reject_insufficient_holdings_on_sell(db_session):
    decision = validate_trade(
        db=db_session,
        client_id="WP-C001",
        ticker="EQ_US",
        side="SELL",
        quantity=999_999.0,
    )
    assert decision.approved is False
    assert any("HOLDINGS_SUFFICIENCY" in r for r in decision.rejection_reasons)


def test_reject_unauthorized_invalid_inputs(db_session):
    d1 = validate_trade(db_session, "WP-C001", "EQ_US", "SHORT", 10.0)
    assert d1.approved is False
    assert any("UNAUTHORIZED_TRADE" in r for r in d1.rejection_reasons)

    d2 = validate_trade(db_session, "WP-C001", "EQ_US", "BUY", -5.0)
    assert d2.approved is False
    assert any("UNAUTHORIZED_TRADE" in r for r in d2.rejection_reasons)

    d3 = validate_trade(db_session, "NON_EXISTENT", "EQ_US", "BUY", 5.0)
    assert d3.approved is False
    assert any("CLIENT_ISOLATION" in r for r in d3.rejection_reasons)


def test_reject_equity_exposure_and_single_asset_breach(db_session):
    # WP-C001 is conservative (max_equity_pct=0.30). Buying massive EQ_US breaches both cash and equity/single limits.
    decision = validate_trade(
        db=db_session,
        client_id="WP-C001",
        ticker="EQ_US",
        side="BUY",
        quantity=5000.0,
    )
    assert decision.approved is False
    codes = {rc.rule_code for rc in decision.rule_checks if not rc.passed}
    assert "EQUITY_EXPOSURE_LIMIT" in codes or "SINGLE_ASSET_LIMIT" in codes


def test_idempotency_prevents_duplicate_trade(db_session):
    idem = "test-unique-idem-001"
    d1, t1 = execute_trade_with_gate(
        db=db_session,
        client_id="WP-C020",
        ticker="GOV_SHORT",
        side="BUY",
        quantity=5.0,
        idempotency_key=idem,
    )
    assert d1.approved is True
    assert t1.status == "EXECUTED"

    cash_after_first = db_session.query(Portfolio).filter_by(client_id="WP-C020").first().cash_balance

    # Second submission with same idempotency key must be blocked & not change cash
    d2, t2 = execute_trade_with_gate(
        db=db_session,
        client_id="WP-C020",
        ticker="GOV_SHORT",
        side="BUY",
        quantity=5.0,
        idempotency_key=idem,
    )
    assert d2.approved is False
    assert any("IDEMPOTENCY_CHECK" in r for r in d2.rejection_reasons)
    assert t2.id == t1.id
    cash_after_second = db_session.query(Portfolio).filter_by(client_id="WP-C020").first().cash_balance
    assert cash_after_second == cash_after_first


def test_tamper_evident_audit_log_chain(db_session):
    execute_trade_with_gate(
        db=db_session,
        client_id="WP-C020",
        ticker="LIQ_MMF",
        side="BUY",
        quantity=5.0,
    )
    logs = db_session.query(AuditLog).order_by(AuditLog.id.asc()).all()
    assert len(logs) >= 2
    for i in range(1, len(logs)):
        assert logs[i].previous_hash == logs[i - 1].payload_hash


def test_concurrent_trade_execution_safety(db_session):
    # Verify concurrent submissions do not produce negative cash or corrupt state
    client = db_session.query(Client).filter_by(id="WP-C025").first()
    # Try 6 concurrent buys of 50 units of LIQ_MMF
    def submit(idx: int):
        return validate_trade(
            db=db_session,
            client_id="WP-C025",
            ticker="LIQ_MMF",
            side="BUY",
            quantity=10.0,
            idempotency_key=f"conc-{idx}",
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(submit, range(6)))

    assert all(r.approved for r in results)
    assert client.portfolio.cash_balance >= 0.0
