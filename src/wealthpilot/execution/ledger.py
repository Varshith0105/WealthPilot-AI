"""Atomic trade execution ledger with idempotency, locking, and tamper-evident audit logging."""

from datetime import datetime, timezone
import hashlib
import json
import threading
import uuid
from typing import Any, Dict, List, Optional

import numpy as np
from sqlalchemy.orm import Session

from wealthpilot.compliance.engine import ComplianceDecision, validate_trade
from wealthpilot.models.orm import (
    Asset,
    AuditLog,
    Client,
    ComplianceEvent,
    Portfolio,
    PortfolioHolding,
    Trade,
    TradeApproval,
)

# Per-client in-process lock to serialize concurrent trade submissions safely
_CLIENT_LOCKS: Dict[str, threading.Lock] = {}
_LOCK_REGISTRY_MUTEX = threading.Lock()


def _get_client_lock(client_id: str) -> threading.Lock:
    with _LOCK_REGISTRY_MUTEX:
        if client_id not in _CLIENT_LOCKS:
            _CLIENT_LOCKS[client_id] = threading.Lock()
        return _CLIENT_LOCKS[client_id]


def append_audit_log(
    db: Session,
    event_type: str,
    client_id: Optional[str],
    actor: str,
    action: str,
    outcome: str,
    details_dict: dict,
    previous_hash_override: Optional[str] = None,
    defer_add: bool = False,
) -> AuditLog:
    """Append a hash-chained tamper-evident audit log entry."""
    if previous_hash_override is not None:
        previous_hash = previous_hash_override
    else:
        last_hash = db.query(AuditLog.payload_hash).order_by(AuditLog.id.desc()).limit(1).scalar()
        previous_hash = last_hash if last_hash else "GENESIS"
    details_str = json.dumps(details_dict, sort_keys=True, default=str)
    payload_hash = hashlib.sha256(f"{previous_hash}|{details_str}".encode("utf-8")).hexdigest()
    entry = AuditLog(
        event_type=event_type,
        client_id=client_id,
        actor=actor,
        action=action,
        outcome=outcome,
        payload_hash=payload_hash,
        previous_hash=previous_hash,
        details=details_str,
    )
    if not defer_add:
        db.add(entry)
    return entry


def execute_trade_with_gate(
    db: Session,
    client_id: str,
    ticker: str,
    side: str,
    quantity: float,
    idempotency_key: Optional[str] = None,
    simulation_id: Optional[str] = None,
    market_prices: Optional[Dict[str, float]] = None,
    cov_matrix: Optional[np.ndarray] = None,
    asset_tickers_order: Optional[List[str]] = None,
    actor: str = "ExecutionEngine",
    auto_commit: bool = True,
    all_assets: Optional[List[Asset]] = None,
    asset_by_ticker: Optional[Dict[str, Asset]] = None,
    audit_state: Optional[Dict[str, str]] = None,
    client: Optional[Client] = None,
    seen_idem_keys: Optional[set] = None,
    bulk_buffer: Optional[Dict[str, List[Dict[str, Any]]]] = None,
) -> tuple[ComplianceDecision, Optional[Trade]]:
    """
    Validate and atomically execute a trade.
    If compliance rejects, portfolio state remains completely unchanged,
    and the rejection is recorded in trades, compliance_events, and audit_logs.
    """
    lock = _get_client_lock(client_id)
    idem_key = idempotency_key or f"idem-{uuid.uuid4().hex}"

    with lock:
        decision = validate_trade(
            db=db,
            client_id=client_id,
            ticker=ticker,
            side=side,
            quantity=quantity,
            idempotency_key=idem_key,
            market_prices=market_prices,
            cov_matrix=cov_matrix,
            asset_tickers_order=asset_tickers_order,
            all_assets=all_assets,
            asset_by_ticker=asset_by_ticker,
            client=client,
            seen_idem_keys=seen_idem_keys,
        )

        # Check if duplicate idempotency key already exists
        if any(not rc.passed and rc.rule_code == "IDEMPOTENCY_CHECK" for rc in decision.rule_checks):
            existing_trade = db.query(Trade).filter_by(idempotency_key=idem_key).first()
            if existing_trade is not None:
                return decision, existing_trade

        if seen_idem_keys is not None:
            seen_idem_keys.add(idem_key)

        asset = asset_by_ticker.get(ticker) if asset_by_ticker else db.query(Asset).filter_by(ticker=ticker).first()
        if client is None:
            client = db.query(Client).filter_by(id=client_id).first()
        if not asset or not client or not client.portfolio:
            # Record compliance event if client exists
            if client:
                db.add(
                    ComplianceEvent(
                        client_id=client_id,
                        trade_id=None,
                        rule_code="CLIENT_ISOLATION",
                        decision="REJECTED",
                        reason="; ".join(decision.rejection_reasons),
                        details=json.dumps({"ticker": ticker, "side": side, "quantity": quantity}),
                    )
                )
                append_audit_log(
                    db,
                    event_type="COMPLIANCE_REJECTION",
                    client_id=client_id,
                    actor=actor,
                    action=f"REJECT_{side}_{ticker}",
                    outcome="REJECTED",
                    details_dict={"reasons": decision.rejection_reasons},
                )
                if auto_commit:
                    db.commit()
                else:
                    db.flush()
            return decision, None

        trade_id = f"TRD-{uuid.uuid4().hex[:12].upper()}"
        rule_checks_payload = [
            {"rule_code": rc.rule_code, "passed": rc.passed, "message": rc.message}
            for rc in decision.rule_checks
        ]

        if not decision.approved:
            rej_reason = "; ".join(decision.rejection_reasons)
            failed_codes = [rc.rule_code for rc in decision.rule_checks if not rc.passed]
            rule_code_str = ",".join(failed_codes) if failed_codes else "COMPLIANCE_GATE"
            rule_checks_str = json.dumps(rule_checks_payload)
            details_json = json.dumps({"ticker": ticker, "side": decision.side, "quantity": quantity})
            audit_entry = append_audit_log(
                db,
                event_type="TRADE_REJECTED",
                client_id=client_id,
                actor=actor,
                action=f"REJECT_{decision.side}_{ticker}",
                outcome="REJECTED",
                details_dict={
                    "trade_id": trade_id,
                    "ticker": ticker,
                    "quantity": quantity,
                    "reasons": decision.rejection_reasons,
                },
                previous_hash_override=audit_state.get("last_hash") if audit_state else None,
                defer_add=bulk_buffer is not None,
            )
            if audit_state is not None:
                audit_state["last_hash"] = audit_entry.payload_hash
            if bulk_buffer is not None:
                now = datetime.now(timezone.utc)
                bulk_buffer["trades"].append({
                    "id": trade_id, "idempotency_key": idem_key, "client_id": client_id,
                    "asset_id": asset.id, "side": decision.side, "quantity": quantity,
                    "price": decision.estimated_price, "gross_amount": decision.gross_amount,
                    "transaction_cost": decision.transaction_cost, "net_amount": decision.net_amount,
                    "status": "REJECTED", "compliance_decision": "REJECTED",
                    "rejection_reason": rej_reason, "simulation_id": simulation_id, "created_at": now,
                })
                bulk_buffer["approvals"].append({
                    "trade_id": trade_id, "client_id": client_id, "approved": False,
                    "rule_checks_json": rule_checks_str, "checked_by": "DeterministicComplianceGate",
                    "created_at": now,
                })
                bulk_buffer["events"].append({
                    "client_id": client_id, "trade_id": trade_id, "rule_code": rule_code_str,
                    "decision": "REJECTED", "reason": rej_reason, "details": details_json,
                    "created_at": now,
                })
                bulk_buffer["audits"].append({
                    "event_type": audit_entry.event_type, "client_id": audit_entry.client_id,
                    "actor": audit_entry.actor, "action": audit_entry.action,
                    "outcome": audit_entry.outcome, "payload_hash": audit_entry.payload_hash,
                    "previous_hash": audit_entry.previous_hash, "details": audit_entry.details,
                    "created_at": now,
                })
                return decision, None
            rejected_trade = Trade(
                id=trade_id,
                idempotency_key=idem_key,
                client_id=client_id,
                asset_id=asset.id,
                side=decision.side,
                quantity=quantity,
                price=decision.estimated_price,
                gross_amount=decision.gross_amount,
                transaction_cost=decision.transaction_cost,
                net_amount=decision.net_amount,
                status="REJECTED",
                compliance_decision="REJECTED",
                rejection_reason=rej_reason,
                simulation_id=simulation_id,
            )
            db.add(rejected_trade)
            db.add(TradeApproval(trade_id=trade_id, client_id=client_id, approved=False, rule_checks_json=rule_checks_str))
            db.add(ComplianceEvent(client_id=client_id, trade_id=trade_id, rule_code=rule_code_str, decision="REJECTED", reason=rej_reason, details=details_json))
            if auto_commit:
                db.commit()
            return decision, rejected_trade

        # Atomic execution block
        try:
            portfolio: Portfolio = client.portfolio
            holding = next((h for h in portfolio.holdings if h.asset_id == asset.id), None)

            if decision.side == "BUY":
                if portfolio.cash_balance + 1e-6 < decision.net_amount:
                    raise ValueError("Insufficient cash at execution commit time.")
                portfolio.cash_balance = round(portfolio.cash_balance - decision.net_amount, 2)
                if holding:
                    new_qty = round(holding.quantity + quantity, 4)
                    total_cost = holding.quantity * holding.avg_cost + decision.gross_amount
                    holding.avg_cost = round(total_cost / max(new_qty, 1e-8), 4)
                    holding.quantity = new_qty
                    holding.market_price = decision.estimated_price
                    holding.market_value = round(new_qty * decision.estimated_price, 2)
                else:
                    holding = PortfolioHolding(
                        portfolio_id=portfolio.id,
                        client_id=client_id,
                        asset_id=asset.id,
                        quantity=round(quantity, 4),
                        avg_cost=decision.estimated_price,
                        market_price=decision.estimated_price,
                        market_value=round(quantity * decision.estimated_price, 2),
                        weight=0.0,
                    )
                    portfolio.holdings.append(holding)
            else:  # SELL
                if not holding or holding.quantity + 1e-6 < quantity:
                    raise ValueError("Insufficient holdings at execution commit time.")
                portfolio.cash_balance = round(portfolio.cash_balance + decision.net_amount, 2)
                holding.quantity = round(max(0.0, holding.quantity - quantity), 4)
                holding.market_price = decision.estimated_price
                holding.market_value = round(holding.quantity * decision.estimated_price, 2)

            # Recompute portfolio totals & weights in-memory
            all_holdings = list(portfolio.holdings)
            invested = sum(h.market_value for h in all_holdings)
            portfolio.invested_value = round(invested, 2)
            portfolio.total_value = round(portfolio.cash_balance + invested, 2)
            if client.initial_capital > 0:
                portfolio.unrealized_return_pct = round(
                    ((portfolio.total_value - client.initial_capital) / client.initial_capital) * 100.0, 2
                )
            for h in all_holdings:
                h.weight = round(h.market_value / max(portfolio.total_value, 1e-6), 6)

            rule_checks_str = json.dumps(rule_checks_payload)
            details_json = json.dumps({"ticker": ticker, "side": decision.side, "quantity": quantity})
            audit_entry = append_audit_log(
                db,
                event_type="TRADE_EXECUTED",
                client_id=client_id,
                actor=actor,
                action=f"EXECUTE_{decision.side}_{ticker}",
                outcome="EXECUTED",
                details_dict={
                    "trade_id": trade_id,
                    "ticker": ticker,
                    "side": decision.side,
                    "quantity": round(quantity, 4),
                    "price": decision.estimated_price,
                    "net_amount": decision.net_amount,
                },
                previous_hash_override=audit_state.get("last_hash") if audit_state else None,
                defer_add=bulk_buffer is not None,
            )
            if audit_state is not None:
                audit_state["last_hash"] = audit_entry.payload_hash
            if bulk_buffer is not None:
                now = datetime.now(timezone.utc)
                bulk_buffer["trades"].append({
                    "id": trade_id, "idempotency_key": idem_key, "client_id": client_id,
                    "asset_id": asset.id, "side": decision.side, "quantity": round(quantity, 4),
                    "price": decision.estimated_price, "gross_amount": decision.gross_amount,
                    "transaction_cost": decision.transaction_cost, "net_amount": decision.net_amount,
                    "status": "EXECUTED", "compliance_decision": "APPROVED",
                    "rejection_reason": None, "simulation_id": simulation_id, "created_at": now,
                })
                bulk_buffer["approvals"].append({
                    "trade_id": trade_id, "client_id": client_id, "approved": True,
                    "rule_checks_json": rule_checks_str, "checked_by": "DeterministicComplianceGate",
                    "created_at": now,
                })
                bulk_buffer["events"].append({
                    "client_id": client_id, "trade_id": trade_id, "rule_code": "ALL_CHECKS_PASSED",
                    "decision": "APPROVED", "reason": "All deterministic compliance and risk invariants passed.",
                    "details": details_json, "created_at": now,
                })
                bulk_buffer["audits"].append({
                    "event_type": audit_entry.event_type, "client_id": audit_entry.client_id,
                    "actor": audit_entry.actor, "action": audit_entry.action,
                    "outcome": audit_entry.outcome, "payload_hash": audit_entry.payload_hash,
                    "previous_hash": audit_entry.previous_hash, "details": audit_entry.details,
                    "created_at": now,
                })
                return decision, None

            executed_trade = Trade(
                id=trade_id,
                idempotency_key=idem_key,
                client_id=client_id,
                asset_id=asset.id,
                side=decision.side,
                quantity=round(quantity, 4),
                price=decision.estimated_price,
                gross_amount=decision.gross_amount,
                transaction_cost=decision.transaction_cost,
                net_amount=decision.net_amount,
                status="EXECUTED",
                compliance_decision="APPROVED",
                rejection_reason=None,
                simulation_id=simulation_id,
            )
            db.add(executed_trade)
            db.add(TradeApproval(trade_id=trade_id, client_id=client_id, approved=True, rule_checks_json=rule_checks_str))
            db.add(ComplianceEvent(client_id=client_id, trade_id=trade_id, rule_code="ALL_CHECKS_PASSED", decision="APPROVED", reason="All deterministic compliance and risk invariants passed.", details=details_json))
            if auto_commit:
                db.commit()
            return decision, executed_trade
        except Exception:
            db.rollback()
            raise
