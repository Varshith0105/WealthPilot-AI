"""Deterministic synthetic dataset generator for 50 clients, 8 assets, and 2-year market prices."""

from datetime import date, timedelta
import hashlib
import json
import logging
from typing import Dict, List, Tuple

import numpy as np
from sqlalchemy.orm import Session

from wealthpilot.models.orm import (
    Asset,
    AuditLog,
    Client,
    ClientConstraint,
    ComplianceRule,
    MarketPrice,
    Portfolio,
    PortfolioHolding,
    UserProfile,
)

logger = logging.getLogger(__name__)

ASSET_UNIVERSE = [
    {
        "ticker": "EQ_US",
        "name": "US Equity Index Fund",
        "category": "equity",
        "risk_tier": "high",
        "expected_annual_return": 0.105,
        "annual_volatility": 0.165,
        "expense_ratio": 0.0008,
        "liquidity_score": 0.96,
        "initial_price": 120.0,
    },
    {
        "ticker": "EQ_GLB",
        "name": "Global Equity Index Fund",
        "category": "equity",
        "risk_tier": "high",
        "expected_annual_return": 0.095,
        "annual_volatility": 0.175,
        "expense_ratio": 0.0012,
        "liquidity_score": 0.94,
        "initial_price": 95.0,
    },
    {
        "ticker": "GOV_10Y",
        "name": "10Y Treasury Government Bond",
        "category": "gov_bond",
        "risk_tier": "low",
        "expected_annual_return": 0.043,
        "annual_volatility": 0.055,
        "expense_ratio": 0.0005,
        "liquidity_score": 0.99,
        "initial_price": 100.0,
    },
    {
        "ticker": "GOV_SHORT",
        "name": "Short-Term Government Bond",
        "category": "gov_bond",
        "risk_tier": "low",
        "expected_annual_return": 0.036,
        "annual_volatility": 0.022,
        "expense_ratio": 0.0004,
        "liquidity_score": 0.99,
        "initial_price": 102.0,
    },
    {
        "ticker": "CORP_IG",
        "name": "Investment Grade Corporate Bond",
        "category": "corp_bond",
        "risk_tier": "medium",
        "expected_annual_return": 0.054,
        "annual_volatility": 0.068,
        "expense_ratio": 0.0015,
        "liquidity_score": 0.90,
        "initial_price": 105.0,
    },
    {
        "ticker": "CORP_HY",
        "name": "High-Yield Corporate Bond",
        "category": "corp_bond",
        "risk_tier": "high",
        "expected_annual_return": 0.075,
        "annual_volatility": 0.115,
        "expense_ratio": 0.0035,
        "liquidity_score": 0.80,
        "initial_price": 88.0,
    },
    {
        "ticker": "GOLD_SPOT",
        "name": "Gold Bullion ETF",
        "category": "gold",
        "risk_tier": "medium",
        "expected_annual_return": 0.058,
        "annual_volatility": 0.130,
        "expense_ratio": 0.0020,
        "liquidity_score": 0.95,
        "initial_price": 185.0,
    },
    {
        "ticker": "LIQ_MMF",
        "name": "Liquid Money Market Fund",
        "category": "liquid",
        "risk_tier": "low",
        "expected_annual_return": 0.032,
        "annual_volatility": 0.006,
        "expense_ratio": 0.0003,
        "liquidity_score": 1.00,
        "initial_price": 50.0,
    },
]

# 8x8 correlation matrix matching ASSET_UNIVERSE order
BASE_CORRELATION = np.array([
    [1.00, 0.84, -0.20, -0.08,  0.30,  0.56, -0.05,  0.02],  # EQ_US
    [0.84, 1.00, -0.18, -0.06,  0.28,  0.52, -0.02,  0.02],  # EQ_GLB
    [-0.20, -0.18, 1.00,  0.65,  0.55,  0.10,  0.18,  0.10], # GOV_10Y
    [-0.08, -0.06, 0.65,  1.00,  0.40,  0.05,  0.10,  0.25], # GOV_SHORT
    [0.30, 0.28,  0.55,  0.40,  1.00,  0.60,  0.08,  0.08],  # CORP_IG
    [0.56, 0.52,  0.10,  0.05,  0.60,  1.00,  0.05,  0.03],  # CORP_HY
    [-0.05, -0.02, 0.18,  0.10,  0.08,  0.05,  1.00,  0.05], # GOLD_SPOT
    [0.02, 0.02,  0.10,  0.25,  0.08,  0.03,  0.05,  1.00],  # LIQ_MMF
])

COMPLIANCE_RULES = [
    ("CLIENT_ISOLATION", "Client Portfolio Isolation", "Prevent cross-client portfolio access or trade execution.", "CRITICAL"),
    ("CASH_SUFFICIENCY", "Available Cash Sufficiency", "Buy order net amount (including transaction costs) cannot exceed available cash.", "CRITICAL"),
    ("HOLDINGS_SUFFICIENCY", "Holdings Sufficiency", "Sell order quantity cannot exceed currently held asset quantity.", "CRITICAL"),
    ("PROHIBITED_ASSET", "Prohibited Asset Check", "Reject trades in client-prohibited assets or disallowed asset categories.", "CRITICAL"),
    ("SINGLE_ASSET_LIMIT", "Single Asset Concentration Limit", "Post-trade single asset weight cannot exceed client max_single_asset_pct.", "CRITICAL"),
    ("EQUITY_EXPOSURE_LIMIT", "Equity Exposure Ceiling", "Post-trade total equity category weight cannot exceed client max_equity_pct.", "CRITICAL"),
    ("LIQUIDITY_FLOOR", "Minimum Liquidity Requirement", "Post-trade cash + liquid instruments must meet client min_liquidity_pct.", "HIGH"),
    ("RISK_CEILING", "Portfolio Volatility Ceiling", "Post-trade estimated annualized portfolio volatility cannot exceed client max_volatility.", "CRITICAL"),
    ("IDEMPOTENCY_CHECK", "Duplicate Transaction Guard", "Reject duplicate transactions sharing an existing idempotency key.", "CRITICAL"),
]

FIRST_NAMES = [
    "Aarav", "Ananya", "Vikram", "Priya", "Rohan", "Meera", "Kabir", "Ishita", "Arjun", "Diya",
    "Siddharth", "Kavya", "Aditya", "Neha", "Dev", "Riya", "Karan", "Sanya", "Nikhil", "Pooja",
    "Rahul", "Shreya", "Varun", "Tara", "Manish",
]
LAST_NAMES = [
    "Sharma", "Patel", "Mehta", "Kapoor", "Nair", "Reddy", "Verma", "Iyer", "Malhotra", "Joshi",
    "Bhatia", "Kulkarni", "Desai", "Agarwal", "Sinha", "Menon", "Rao", "Chopra", "Saxena", "Gupta",
]

PROFILE_TEMPLATES = {
    "conservative": {
        "count": 18,
        "horizon_range": (2, 5),
        "capital_range": (150_000, 600_000),
        "objective": "Capital Preservation & Steady Income",
        "max_single_asset_pct": 0.35,
        "max_equity_pct": 0.30,
        "max_volatility": 0.085,
        "min_liquidity_pct": 0.15,
        "allowed_categories": "equity,gov_bond,corp_bond,gold,liquid",
        "prohibited_assets": "CORP_HY",
        "target_weights": {
            "EQ_US": 0.12,
            "EQ_GLB": 0.08,
            "GOV_10Y": 0.25,
            "GOV_SHORT": 0.20,
            "CORP_IG": 0.15,
            "GOLD_SPOT": 0.05,
            "LIQ_MMF": 0.15,
        },
    },
    "moderate": {
        "count": 20,
        "horizon_range": (6, 12),
        "capital_range": (300_000, 1_500_000),
        "objective": "Balanced Growth & Risk-Adjusted Return",
        "max_single_asset_pct": 0.40,
        "max_equity_pct": 0.65,
        "max_volatility": 0.140,
        "min_liquidity_pct": 0.10,
        "allowed_categories": "equity,gov_bond,corp_bond,gold,liquid",
        "prohibited_assets": "",
        "target_weights": {
            "EQ_US": 0.30,
            "EQ_GLB": 0.20,
            "GOV_10Y": 0.15,
            "GOV_SHORT": 0.05,
            "CORP_IG": 0.10,
            "CORP_HY": 0.05,
            "GOLD_SPOT": 0.05,
            "LIQ_MMF": 0.10,
        },
    },
    "aggressive": {
        "count": 12,
        "horizon_range": (12, 25),
        "capital_range": (500_000, 3_000_000),
        "objective": "Long-Term Capital Appreciation",
        "max_single_asset_pct": 0.50,
        "max_equity_pct": 0.85,
        "max_volatility": 0.220,
        "min_liquidity_pct": 0.05,
        "allowed_categories": "equity,gov_bond,corp_bond,gold,liquid",
        "prohibited_assets": "",
        "target_weights": {
            "EQ_US": 0.42,
            "EQ_GLB": 0.30,
            "GOV_10Y": 0.05,
            "CORP_IG": 0.05,
            "CORP_HY": 0.08,
            "GOLD_SPOT": 0.05,
            "LIQ_MMF": 0.05,
        },
    },
}


def generate_correlated_market_series(
    seed: int = 42,
    days: int = 504,
    scenario: str = "normal",
) -> Tuple[List[date], Dict[str, List[Tuple[float, float]]]]:
    """Generate deterministic 2-year (504 trading days) correlated asset prices."""
    rng = np.random.default_rng(seed)
    n_assets = len(ASSET_UNIVERSE)

    annual_returns = np.array([a["expected_annual_return"] for a in ASSET_UNIVERSE], dtype=float)
    annual_vols = np.array([a["annual_volatility"] for a in ASSET_UNIVERSE], dtype=float)
    corr = BASE_CORRELATION.copy()

    # Adjust scenario parameters deterministically
    if scenario == "bull":
        annual_returns[:2] += 0.08
        annual_vols[:2] *= 0.85
    elif scenario == "bear":
        annual_returns[:2] = -0.16
        annual_returns[5] = -0.06
        annual_vols[:2] *= 1.35
    elif scenario == "high_volatility":
        annual_vols *= 1.85
    elif scenario == "rate_shock":
        annual_returns[2] = -0.08
        annual_returns[4] = -0.05
        annual_returns[0] -= 0.04
        annual_vols[2] *= 1.7
    elif scenario == "credit_deterioration":
        annual_returns[4] = -0.04
        annual_returns[5] = -0.14
        annual_vols[5] *= 1.8
    elif scenario == "liquidity_stress":
        annual_returns[:6] -= 0.05
        annual_vols *= 1.5
    elif scenario == "correlated_decline":
        annual_returns[:7] = -0.12
        corr[:7, :7] = np.clip(corr[:7, :7] + 0.45, -0.99, 0.99)
        np.fill_diagonal(corr, 1.0)

    # Ensure PSD for Cholesky
    eigvals, eigvecs = np.linalg.eigh(corr)
    eigvals = np.maximum(eigvals, 1e-6)
    corr_psd = eigvecs @ np.diag(eigvals) @ eigvecs.T
    d = np.sqrt(np.diag(corr_psd))
    corr_psd = corr_psd / np.outer(d, d)
    chol = np.linalg.cholesky(corr_psd)

    dt = 1.0 / 252.0
    daily_drift = (annual_returns - 0.5 * (annual_vols ** 2)) * dt
    daily_vol = annual_vols * np.sqrt(dt)

    start_date = date(2024, 1, 2)
    dates: List[date] = []
    cur = start_date
    while len(dates) < days:
        if cur.weekday() < 5:
            dates.append(cur)
        cur += timedelta(days=1)

    z = rng.standard_normal((days, n_assets))
    correlated_z = z @ chol.T
    daily_log_returns = daily_drift + correlated_z * daily_vol
    daily_simple_returns = np.exp(daily_log_returns) - 1.0

    series: Dict[str, List[Tuple[float, float]]] = {}
    for idx, asset in enumerate(ASSET_UNIVERSE):
        prices = [asset["initial_price"]]
        rets = [0.0]
        for day_idx in range(1, days):
            r = float(daily_simple_returns[day_idx, idx])
            p = round(prices[-1] * (1.0 + r), 4)
            prices.append(p)
            rets.append(round(r, 6))
        series[asset["ticker"]] = list(zip(prices, rets))

    return dates, series


def seed_database(db: Session, seed: int = 42, force: bool = False) -> bool:
    """Seed 50 synthetic clients, 8 assets, compliance rules, and 2Y market prices."""
    if not db.query(UserProfile).filter_by(user_key="default").first():
        db.add(UserProfile(user_key="default", display_name="Admin", role_title="Portfolio Ops"))
        db.flush()

    existing_clients = db.query(Client).count()
    if existing_clients >= 50 and not force:
        db.commit()
        return False

    if force:
        db.query(PortfolioHolding).delete()
        db.query(Portfolio).delete()
        db.query(ClientConstraint).delete()
        db.query(Client).delete()
        db.query(MarketPrice).delete()
        db.query(Asset).delete()
        db.query(ComplianceRule).delete()
        db.commit()

    # 1. Compliance Rules
    for code, name, desc, severity in COMPLIANCE_RULES:
        if not db.query(ComplianceRule).filter_by(rule_code=code).first():
            db.add(ComplianceRule(rule_code=code, name=name, description=desc, severity=severity, enabled=True))
    db.flush()

    # 2. Assets
    asset_map: Dict[str, Asset] = {}
    for item in ASSET_UNIVERSE:
        asset = db.query(Asset).filter_by(ticker=item["ticker"]).first()
        if not asset:
            asset = Asset(
                ticker=item["ticker"],
                name=item["name"],
                category=item["category"],
                risk_tier=item["risk_tier"],
                expected_annual_return=item["expected_annual_return"],
                annual_volatility=item["annual_volatility"],
                expense_ratio=item["expense_ratio"],
                liquidity_score=item["liquidity_score"],
            )
            db.add(asset)
            db.flush()
        asset_map[item["ticker"]] = asset

    # 3. Market Prices (Normal scenario 504 days)
    if db.query(MarketPrice).filter_by(scenario="normal").count() == 0:
        dates, series = generate_correlated_market_series(seed=seed, days=504, scenario="normal")
        price_rows = []
        for ticker, asset in asset_map.items():
            for d, (price, ret) in zip(dates, series[ticker]):
                price_rows.append(
                    MarketPrice(
                        asset_id=asset.id,
                        price_date=d,
                        price=price,
                        daily_return=ret,
                        scenario="normal",
                    )
                )
        db.bulk_save_objects(price_rows)
        db.flush()

    # Latest prices for portfolio valuation
    latest_prices: Dict[str, float] = {}
    for ticker, asset in asset_map.items():
        latest = (
            db.query(MarketPrice)
            .filter_by(asset_id=asset.id, scenario="normal")
            .order_by(MarketPrice.price_date.desc())
            .first()
        )
        latest_prices[ticker] = latest.price if latest else 100.0

    # 4. 50 Synthetic Clients
    rng = np.random.default_rng(seed)
    client_idx = 1
    for profile_name, cfg in PROFILE_TEMPLATES.items():
        for _ in range(cfg["count"]):
            cid = f"WP-C{client_idx:03d}"
            fname = FIRST_NAMES[(client_idx - 1) % len(FIRST_NAMES)]
            lname = LAST_NAMES[((client_idx - 1) * 3) % len(LAST_NAMES)]
            name = f"{fname} {lname}"
            email = f"{fname.lower()}.{lname.lower()}.{client_idx}@wealthpilot.demo"
            horizon = int(rng.integers(cfg["horizon_range"][0], cfg["horizon_range"][1] + 1))
            capital = float(round(rng.uniform(cfg["capital_range"][0], cfg["capital_range"][1]), 2))

            client = Client(
                id=cid,
                name=name,
                email=email,
                risk_profile=profile_name,
                investment_horizon_years=horizon,
                investment_objective=cfg["objective"],
                initial_capital=capital,
                liquidity_requirement_pct=cfg["min_liquidity_pct"],
            )
            db.add(client)
            db.flush()

            constraint = ClientConstraint(
                client_id=cid,
                max_single_asset_pct=cfg["max_single_asset_pct"],
                max_equity_pct=cfg["max_equity_pct"],
                max_volatility=cfg["max_volatility"],
                min_liquidity_pct=cfg["min_liquidity_pct"],
                allowed_categories=cfg["allowed_categories"],
                prohibited_assets=cfg["prohibited_assets"],
            )
            db.add(constraint)

            # Allocate initial portfolio: keep min_liquidity_pct + 2% buffer in cash, invest remainder
            cash_pct = min(0.25, cfg["min_liquidity_pct"] + 0.02)
            cash_balance = round(capital * cash_pct, 2)
            investable = capital - cash_balance

            weights = cfg["target_weights"]
            total_w = sum(weights.values())
            portfolio = Portfolio(
                client_id=cid,
                cash_balance=cash_balance,
                invested_value=0.0,
                total_value=capital,
                unrealized_return_pct=0.0,
                annualized_volatility=0.06 if profile_name == "conservative" else (0.10 if profile_name == "moderate" else 0.145),
                sharpe_ratio=0.75 if profile_name == "conservative" else (0.88 if profile_name == "moderate" else 0.92),
                max_drawdown=-0.04 if profile_name == "conservative" else (-0.08 if profile_name == "moderate" else -0.13),
                compliance_status="COMPLIANT",
            )
            db.add(portfolio)
            db.flush()

            invested_val = 0.0
            for ticker, w in weights.items():
                norm_w = w / total_w
                alloc_amt = investable * norm_w
                price = latest_prices[ticker]
                qty = round(alloc_amt / price, 4)
                mkt_val = round(qty * price, 2)
                invested_val += mkt_val
                db.add(
                    PortfolioHolding(
                        portfolio_id=portfolio.id,
                        client_id=cid,
                        asset_id=asset_map[ticker].id,
                        quantity=qty,
                        avg_cost=price,
                        market_price=price,
                        market_value=mkt_val,
                        weight=round(mkt_val / capital, 6),
                    )
                )

            portfolio.invested_value = round(invested_val, 2)
            portfolio.total_value = round(cash_balance + invested_val, 2)
            # Re-normalize holding weights against actual total_value
            db.flush()
            for h in portfolio.holdings:
                h.weight = round(h.market_value / portfolio.total_value, 6)

            client_idx += 1

    # Initial tamper-evident audit entry
    payload = json.dumps({"clients": 50, "assets": len(ASSET_UNIVERSE), "seed": seed}, sort_keys=True)
    payload_hash = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    db.add(
        AuditLog(
            event_type="SYSTEM_SEED",
            client_id=None,
            actor="SystemInitializer",
            action="SEED_SYNTHETIC_DATASET",
            outcome="SUCCESS",
            payload_hash=payload_hash,
            previous_hash="GENESIS",
            details=payload,
        )
    )
    db.commit()
    logger.info("Seeded 50 synthetic clients, 8 assets, and 2-year market prices.")
    return True
