"""Tests for 50 synthetic clients, financial mathematics, and constrained optimization."""

import numpy as np
import pandas as pd
from hypothesis import given, settings as hyp_settings
from hypothesis import strategies as st

from wealthpilot.database.seed import ASSET_UNIVERSE, generate_correlated_market_series
from wealthpilot.finance.metrics import (
    compute_covariance_matrix,
    compute_daily_returns,
    compute_expected_annual_returns,
    max_drawdown,
    portfolio_valuation,
    portfolio_volatility,
    portfolio_weighted_return,
    sharpe_ratio,
    transaction_cost,
)
from wealthpilot.finance.optimizer import optimize_portfolio
from wealthpilot.models.orm import Client


def test_fifty_unique_clients_seeded(db_session):
    clients = db_session.query(Client).all()
    assert len(clients) == 50
    ids = {c.id for c in clients}
    emails = {c.email for c in clients}
    assert len(ids) == 50
    assert len(emails) == 50

    profiles = {c.risk_profile for c in clients}
    assert profiles == {"conservative", "moderate", "aggressive"}

    cons_c = db_session.query(Client).filter_by(risk_profile="conservative").first()
    agg_c = db_session.query(Client).filter_by(risk_profile="aggressive").first()
    assert cons_c.constraints.max_equity_pct < agg_c.constraints.max_equity_pct
    assert cons_c.constraints.max_volatility < agg_c.constraints.max_volatility
    assert "CORP_HY" in cons_c.constraints.prohibited_assets


def test_financial_metrics_calculations():
    dates, series = generate_correlated_market_series(seed=42, days=252, scenario="normal")
    tickers = [a["ticker"] for a in ASSET_UNIVERSE]
    df_p = pd.DataFrame({t: [p for p, _ in series[t]] for t in tickers}, index=pd.to_datetime(dates))
    rets = compute_daily_returns(df_p)
    exp_r = compute_expected_annual_returns(rets)
    cov = compute_covariance_matrix(rets)

    assert len(rets) == 251
    assert len(exp_r) == len(tickers)
    eigvals = np.linalg.eigvalsh(cov.to_numpy())
    assert np.all(eigvals > 0)

    w = np.ones(len(tickers)) / len(tickers)
    p_ret = portfolio_weighted_return(w, exp_r.to_numpy())
    p_vol = portfolio_volatility(w, cov.to_numpy())
    sr = sharpe_ratio(p_ret, p_vol)
    assert p_vol > 0
    assert isinstance(sr, float)

    dd = max_drawdown([100.0, 120.0, 90.0, 110.0])
    assert abs(dd - (-0.25)) < 1e-6

    inv, tot = portfolio_valuation(10_000.0, [(10.0, 100.0), (5.0, 200.0)])
    assert inv == 2000.0
    assert tot == 12_000.0
    assert transaction_cost(10_000.0, bps=10.0) == 10.0


def test_constrained_optimization_respects_all_limits():
    dates, series = generate_correlated_market_series(seed=42, days=252, scenario="normal")
    tickers = [a["ticker"] for a in ASSET_UNIVERSE]
    cats = {a["ticker"]: a["category"] for a in ASSET_UNIVERSE}
    df_p = pd.DataFrame({t: [p for p, _ in series[t]] for t in tickers}, index=pd.to_datetime(dates))
    rets = compute_daily_returns(df_p)
    exp_r = compute_expected_annual_returns(rets)
    cov = compute_covariance_matrix(rets)

    res = optimize_portfolio(
        tickers=tickers,
        categories=cats,
        expected_returns=exp_r,
        cov_matrix=cov,
        risk_profile="conservative",
        max_single_asset_pct=0.35,
        max_equity_pct=0.30,
        max_volatility=0.085,
        min_liquidity_pct=0.15,
        allowed_categories=["equity", "gov_bond", "corp_bond", "gold", "liquid"],
        prohibited_assets=["CORP_HY"],
    )
    assert res.feasible is True
    assert abs(sum(res.weights.values()) - 1.0) < 1e-4
    assert res.weights.get("CORP_HY", 0.0) == 0.0
    assert res.expected_volatility <= 0.085 + 1e-4
    eq_w = sum(res.weights[t] for t in tickers if cats[t] == "equity")
    assert eq_w <= 0.30 + 1e-3
    liq_w = sum(res.weights[t] for t in tickers if cats[t] == "liquid")
    assert liq_w >= 0.15 - 1e-3


@given(
    weights=st.lists(st.floats(min_value=0.01, max_value=1.0), min_size=5, max_size=5)
)
@hyp_settings(max_examples=25)
def test_property_portfolio_volatility_non_negative(weights):
    w = np.array(weights, dtype=float)
    w = w / w.sum()
    cov = np.eye(5) * 0.04
    vol = portfolio_volatility(w, cov)
    assert vol >= 0.0
    assert abs(w.sum() - 1.0) < 1e-9
