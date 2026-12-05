"""Deterministic Compliance & Risk Validation Gate.

This module is the authoritative safety gate. No upstream AI agent recommendation
is trusted without passing every deterministic invariant check here.
"""

from dataclasses import dataclass, field
import math
from typing import Dict, List, Optional

import numpy as np
from sqlalchemy.orm import Session

from wealthpilot.config import get_settings
from wealthpilot.finance.metrics import portfolio_volatility, transaction_cost
from wealthpilot.models.orm import (
    Asset,
    Client,
    ClientConstraint,
    Portfolio,
    PortfolioHolding,
    Trade,
)


@dataclass
class RuleCheck:
    rule_code: str
    passed: bool
    message: str


@dataclass
class ComplianceDecision:
    approved: bool
    client_id: str
    ticker: str
    side: str
    quantity: float
    estimated_price: float
    gross_amount: float
    transaction_cost: float
    net_amount: float
    rejection_reasons: List[str] = field(default_factory=list)
    rule_checks: List[RuleCheck] = field(default_factory=list)


def validate_trade(
    db: Session,
    client_id: str,
    ticker: str,
    side: str,
    quantity: float,
    idempotency_key: Optional[str] = None,
    market_prices: Optional[Dict[str, float]] = None,
    cov_matrix: Optional[np.ndarray] = None,
    asset_tickers_order: Optional[List[str]] = None,
    all_assets: Optional[List[Asset]] = None,
    asset_by_ticker: Optional[Dict[str, Asset]] = None,
    client: Optional[Client] = None,
    seen_idem_keys: Optional[set] = None,
) -> ComplianceDecision:
    """
    Independently validate a proposed trade against all 10 system invariants.
    Never mutates portfolio state.
    """
    settings = get_settings()
    side = side.upper().strip()
    checks: List[RuleCheck] = []
    rejections: List[str] = []

    def record(code: str, passed: bool, msg: str) -> None:
        checks.append(RuleCheck(rule_code=code, passed=passed, message=msg))
        if not passed:
            rejections.append(f"[{code}] {msg}")

    # 1. Basic input & authorization sanity
    if side not in ("BUY", "SELL"):
        record("UNAUTHORIZED_TRADE", False, f"Invalid trade side '{side}'. Must be BUY or SELL.")
    elif not math.isfinite(quantity) or quantity <= 0:
        record("UNAUTHORIZED_TRADE", False, f"Invalid quantity {quantity}. Must be positive finite.")
    else:
        record("UNAUTHORIZED_TRADE", True, "Trade side and quantity are valid.")

    # 2. Idempotency / duplicate guard
    if idempotency_key:
        if seen_idem_keys is not None:
            is_dup = idempotency_key in seen_idem_keys
        else:
            is_dup = db.query(Trade.id).filter_by(idempotency_key=idempotency_key).first() is not None
        if is_dup:
            record("IDEMPOTENCY_CHECK", False, f"Duplicate idempotency_key '{idempotency_key}'.")
        else:
            record("IDEMPOTENCY_CHECK", True, "Idempotency key is unique.")
    else:
        record("IDEMPOTENCY_CHECK", True, "No duplicate key detected.")

    # 3. Client & Portfolio isolation
    if client is None:
        client = db.query(Client).filter_by(id=client_id).first()
    if all_assets is None:
        all_assets = db.query(Asset).all()
    if asset_by_ticker is None:
        asset_by_ticker = {a.ticker: a for a in all_assets}
    asset = asset_by_ticker.get(ticker)
    if not client or not client.constraints or not client.portfolio:
        record("CLIENT_ISOLATION", False, f"Client '{client_id}' or portfolio/constraints not found.")
        return ComplianceDecision(
            approved=False,
            client_id=client_id,
            ticker=ticker,
            side=side,
            quantity=quantity,
            estimated_price=0.0,
            gross_amount=0.0,
            transaction_cost=0.0,
            net_amount=0.0,
            rejection_reasons=rejections,
            rule_checks=checks,
        )

    portfolio: Portfolio = client.portfolio
    constraints: ClientConstraint = client.constraints

    if portfolio.client_id != client.id:
        record("CLIENT_ISOLATION", False, "Portfolio ownership mismatch detected.")
    else:
        record("CLIENT_ISOLATION", True, f"Verified portfolio ownership for {client_id}.")

    if not asset:
        record("PROHIBITED_ASSET", False, f"Unknown asset ticker '{ticker}'.")
        return ComplianceDecision(
            approved=False,
            client_id=client_id,
            ticker=ticker,
            side=side,
            quantity=quantity,
            estimated_price=0.0,
            gross_amount=0.0,
            transaction_cost=0.0,
            net_amount=0.0,
            rejection_reasons=rejections,
            rule_checks=checks,
        )

    # Determine price
    holdings: List[PortfolioHolding] = list(portfolio.holdings)
    holding_by_asset_id = {h.asset_id: h for h in holdings}
    asset_by_id = {a.id: a for a in all_assets}

    price = 0.0
    if market_prices and ticker in market_prices:
        price = float(market_prices[ticker])
    elif asset.id in holding_by_asset_id:
        price = float(holding_by_asset_id[asset.id].market_price)
    else:
        # Fallback to latest stored price or initial synthetic price
        from wealthpilot.models.orm import MarketPrice
        mp = (
            db.query(MarketPrice)
            .filter_by(asset_id=asset.id)
            .order_by(MarketPrice.price_date.desc())
            .first()
        )
        price = float(mp.price) if mp else 100.0

    gross_amount = round(quantity * price, 2)
    cost = transaction_cost(gross_amount, bps=settings.transaction_cost_bps)
    net_amount = round(gross_amount + cost if side == "BUY" else max(gross_amount - cost, 0.0), 2)

    # 4. Prohibited asset & category check (applies to BUY)
    prohibited = {x.strip() for x in constraints.prohibited_assets.split(",") if x.strip()}
    allowed_cats = {x.strip() for x in constraints.allowed_categories.split(",") if x.strip()}

    if side == "BUY":
        if ticker in prohibited:
            record("PROHIBITED_ASSET", False, f"Asset '{ticker}' is explicitly prohibited for {client_id}.")
        elif asset.category not in allowed_cats:
            record("PROHIBITED_ASSET", False, f"Category '{asset.category}' is not allowed for {client_id}.")
        else:
            record("PROHIBITED_ASSET", True, f"Asset '{ticker}' ({asset.category}) is eligible.")
    else:
        record("PROHIBITED_ASSET", True, "Sell orders are permitted for position reduction.")

    # 5. Cash or Holdings sufficiency
    cur_qty = holding_by_asset_id[asset.id].quantity if asset.id in holding_by_asset_id else 0.0
    if side == "BUY":
        if net_amount > portfolio.cash_balance + 1e-6:
            record(
                "CASH_SUFFICIENCY",
                False,
                f"Required cash ${net_amount:,.2f} exceeds available cash ${portfolio.cash_balance:,.2f}.",
            )
        else:
            record("CASH_SUFFICIENCY", True, "Sufficient cash balance available.")
        record("HOLDINGS_SUFFICIENCY", True, "Not a sell order.")
    else:
        if quantity > cur_qty + 1e-6:
            record(
                "HOLDINGS_SUFFICIENCY",
                False,
                f"Sell quantity {quantity:.4f} exceeds held quantity {cur_qty:.4f} of {ticker}.",
            )
        else:
            record("HOLDINGS_SUFFICIENCY", True, "Sufficient holdings quantity available.")
        record("CASH_SUFFICIENCY", True, "Sell order generates cash.")

    # Simulate post-trade portfolio state without mutating DB
    post_cash = (
        portfolio.cash_balance - net_amount
        if side == "BUY"
        else portfolio.cash_balance + net_amount
    )
    post_values_by_ticker: Dict[str, float] = {}
    post_cat_by_ticker: Dict[str, str] = {}

    for a in all_assets:
        h = holding_by_asset_id.get(a.id)
        q = h.quantity if h else 0.0
        p = (market_prices.get(a.ticker) if market_prices else None) or (h.market_price if h else price)
        if a.ticker == ticker:
            q = q + quantity if side == "BUY" else max(0.0, q - quantity)
            p = price
        val = max(q * float(p), 0.0)
        if val > 0:
            post_values_by_ticker[a.ticker] = val
            post_cat_by_ticker[a.ticker] = a.category

    post_total = max(post_cash + sum(post_values_by_ticker.values()), 1e-6)

    # 6. Single asset concentration limit (on BUY)
    post_asset_weight = post_values_by_ticker.get(ticker, 0.0) / post_total
    if side == "BUY" and post_asset_weight > constraints.max_single_asset_pct + 1e-4:
        record(
            "SINGLE_ASSET_LIMIT",
            False,
            f"Post-trade {ticker} weight {post_asset_weight:.2%} exceeds limit {constraints.max_single_asset_pct:.2%}.",
        )
    else:
        record(
            "SINGLE_ASSET_LIMIT",
            True,
            f"Post-trade {ticker} weight {post_asset_weight:.2%} within {constraints.max_single_asset_pct:.2%} limit.",
        )

    # 7. Equity exposure limit (on BUY of equity)
    post_equity_val = sum(
        v for t, v in post_values_by_ticker.items() if post_cat_by_ticker.get(t) == "equity"
    )
    post_equity_weight = post_equity_val / post_total
    if side == "BUY" and asset.category == "equity" and post_equity_weight > constraints.max_equity_pct + 1e-4:
        record(
            "EQUITY_EXPOSURE_LIMIT",
            False,
            f"Post-trade equity exposure {post_equity_weight:.2%} exceeds ceiling {constraints.max_equity_pct:.2%}.",
        )
    else:
        record(
            "EQUITY_EXPOSURE_LIMIT",
            True,
            f"Post-trade equity exposure {post_equity_weight:.2%} within {constraints.max_equity_pct:.2%} ceiling.",
        )

    # 8. Minimum liquidity requirement
    post_liquid_val = post_cash + sum(
        v for t, v in post_values_by_ticker.items() if post_cat_by_ticker.get(t) == "liquid"
    )
    post_liquid_pct = post_liquid_val / post_total
    if side == "BUY" and asset.category != "liquid" and post_liquid_pct < constraints.min_liquidity_pct - 1e-4:
        record(
            "LIQUIDITY_FLOOR",
            False,
            f"Post-trade liquidity {post_liquid_pct:.2%} falls below floor {constraints.min_liquidity_pct:.2%}.",
        )
    else:
        record(
            "LIQUIDITY_FLOOR",
            True,
            f"Post-trade liquidity {post_liquid_pct:.2%} meets {constraints.min_liquidity_pct:.2%} floor.",
        )

    # 9. Risk / volatility ceiling
    if cov_matrix is not None and asset_tickers_order:
        w_vec = np.array(
            [post_values_by_ticker.get(t, 0.0) / post_total for t in asset_tickers_order],
            dtype=float,
        )
        est_vol = portfolio_volatility(w_vec, cov_matrix)
    else:
        # Conservative weighted volatility approximation using asset annual_volatility
        est_vol = sum(
            (post_values_by_ticker.get(a.ticker, 0.0) / post_total) * a.annual_volatility
            for a in all_assets
        )

    if side == "BUY" and asset.category != "liquid" and est_vol > constraints.max_volatility + 1e-4:
        record(
            "RISK_CEILING",
            False,
            f"Post-trade estimated volatility {est_vol:.2%} exceeds client ceiling {constraints.max_volatility:.2%}.",
        )
    else:
        record(
            "RISK_CEILING",
            True,
            f"Post-trade estimated volatility {est_vol:.2%} within {constraints.max_volatility:.2%} ceiling.",
        )

    approved = len(rejections) == 0
    return ComplianceDecision(
        approved=approved,
        client_id=client_id,
        ticker=ticker,
        side=side,
        quantity=quantity,
        estimated_price=round(price, 4),
        gross_amount=gross_amount,
        transaction_cost=cost,
        net_amount=net_amount,
        rejection_reasons=rejections,
        rule_checks=checks,
    )
