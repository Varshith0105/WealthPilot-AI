"""Constrained convex portfolio optimizer using CVXPY with strict feasibility validation."""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import cvxpy as cp
import numpy as np
import pandas as pd
from scipy.optimize import minimize

from wealthpilot.finance.metrics import (
    portfolio_volatility,
    portfolio_weighted_return,
    sharpe_ratio,
)


RISK_AVERSION_BY_PROFILE = {
    "conservative": 6.0,
    "moderate": 3.0,
    "aggressive": 1.2,
}


@dataclass
class OptimizationResult:
    weights: Dict[str, float]
    expected_return: float
    expected_volatility: float
    sharpe_ratio: float
    feasible: bool
    solver_status: str
    message: str


def optimize_portfolio(
    tickers: List[str],
    categories: Dict[str, str],
    expected_returns: pd.Series,
    cov_matrix: pd.DataFrame,
    risk_profile: str,
    max_single_asset_pct: float,
    max_equity_pct: float,
    max_volatility: float,
    min_liquidity_pct: float,
    allowed_categories: List[str],
    prohibited_assets: List[str],
) -> OptimizationResult:
    """
    Solve constrained mean-variance optimization:
      maximize: mu^T w - lambda * w^T Sigma w
      subject to:
        sum(w) == 1, w >= 0
        w_i <= max_single_asset_pct
        sum(w_equity) <= max_equity_pct
        sum(w_liquid) >= min_liquidity_pct
        w_prohibited == 0
        w^T Sigma w <= max_volatility^2
    """
    n = len(tickers)
    if n == 0:
        return OptimizationResult({}, 0.0, 0.0, 0.0, False, "EMPTY", "No assets provided")

    mu = np.array([float(expected_returns.get(t, 0.04)) for t in tickers], dtype=float)
    sigma = cov_matrix.reindex(index=tickers, columns=tickers).fillna(0.0).to_numpy(dtype=float)
    sigma = 0.5 * (sigma + sigma.T)
    eigvals, eigvecs = np.linalg.eigh(sigma)
    eigvals = np.maximum(eigvals, 1e-6)
    sigma = eigvecs @ np.diag(eigvals) @ eigvecs.T

    lam = RISK_AVERSION_BY_PROFILE.get(risk_profile, 3.0)

    # Fast-path SLSQP solver (0.7ms vs ~60ms CVXPY canonicalization per solve)
    bounds = []
    equity_indices = []
    liquid_indices = []
    for i, t in enumerate(tickers):
        cat = categories.get(t, "")
        if t in prohibited_assets or cat not in allowed_categories:
            bounds.append((0.0, 0.0))
        else:
            bounds.append((0.0, max_single_asset_pct))
        if cat == "equity":
            equity_indices.append(i)
        if cat == "liquid":
            liquid_indices.append(i)

    slsqp_cons = [{"type": "eq", "fun": lambda x: float(np.sum(x) - 1.0)}]
    if equity_indices:
        slsqp_cons.append({"type": "ineq", "fun": lambda x, idx=equity_indices: max_equity_pct - float(np.sum(x[idx]))})
    if liquid_indices:
        slsqp_cons.append({"type": "ineq", "fun": lambda x, idx=liquid_indices: float(np.sum(x[idx])) - min_liquidity_pct})
    slsqp_cons.append({"type": "ineq", "fun": lambda x: (max_volatility ** 2) - float(x.T @ sigma @ x)})

    x0 = np.array([0.0 if b[1] == 0.0 else 1.0 for b in bounds], dtype=float)
    if x0.sum() > 0:
        x0 /= x0.sum()
        try:
            res_slsqp = minimize(
                lambda x: float(-(mu @ x) + lam * (x.T @ sigma @ x)),
                x0,
                method="SLSQP",
                bounds=bounds,
                constraints=slsqp_cons,
                options={"ftol": 1e-8, "maxiter": 100},
            )
            if res_slsqp.success and res_slsqp.x is not None:
                raw_w = np.maximum(res_slsqp.x, 0.0)
                total = float(raw_w.sum())
                if total > 1e-6:
                    norm_w = raw_w / total
                    norm_w = np.where(norm_w < 1e-3, 0.0, norm_w)
                    if norm_w.sum() > 0:
                        norm_w /= norm_w.sum()
                        est_ret = portfolio_weighted_return(norm_w, mu)
                        est_vol = portfolio_volatility(norm_w, sigma)
                        eq_ok = (not equity_indices) or (float(norm_w[equity_indices].sum()) <= max_equity_pct + 1e-3)
                        liq_ok = (not liquid_indices) or (float(norm_w[liquid_indices].sum()) >= min_liquidity_pct - 1e-3)
                        if est_vol <= max_volatility + 1e-4 and eq_ok and liq_ok:
                            return OptimizationResult(
                                weights={t: round(float(norm_w[i]), 6) for i, t in enumerate(tickers)},
                                expected_return=round(est_ret, 6),
                                expected_volatility=round(est_vol, 6),
                                sharpe_ratio=round(sharpe_ratio(est_ret, est_vol), 4),
                                feasible=True,
                                solver_status="OPTIMAL (SLSQP)",
                                message="Constrained optimization converged successfully.",
                            )
        except Exception:
            pass

    w = cp.Variable(n)
    port_ret = mu @ w
    port_var = cp.quad_form(w, cp.psd_wrap(sigma))
    objective = cp.Maximize(port_ret - lam * port_var)

    constraints = [
        cp.sum(w) == 1.0,
        w >= 0.0,
    ]

    equity_indices = []
    liquid_indices = []

    for i, t in enumerate(tickers):
        cat = categories.get(t, "")
        if t in prohibited_assets or cat not in allowed_categories:
            constraints.append(w[i] == 0.0)
        else:
            constraints.append(w[i] <= max_single_asset_pct)

        if cat == "equity":
            equity_indices.append(i)
        if cat == "liquid":
            liquid_indices.append(i)

    if equity_indices:
        constraints.append(cp.sum([w[i] for i in equity_indices]) <= max_equity_pct)
    if liquid_indices:
        constraints.append(cp.sum([w[i] for i in liquid_indices]) >= min_liquidity_pct)

    # Volatility ceiling constraint
    constraints.append(port_var <= (max_volatility ** 2))

    prob = cp.Problem(objective, constraints)
    status = "UNSOLVED"
    try:
        prob.solve(solver=cp.OSQP, warm_start=False)
        status = prob.status
    except Exception:
        try:
            prob.solve(solver=cp.SCS)
            status = prob.status
        except Exception as exc:
            status = f"ERROR: {exc}"

    if w.value is not None and status in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE):
        raw_w = np.maximum(np.asarray(w.value, dtype=float), 0.0)
        total = float(raw_w.sum())
        if total > 1e-6:
            norm_w = raw_w / total
            # Clean tiny dust weights < 0.001
            norm_w = np.where(norm_w < 1e-3, 0.0, norm_w)
            norm_w = norm_w / norm_w.sum()

            est_ret = portfolio_weighted_return(norm_w, mu)
            est_vol = portfolio_volatility(norm_w, sigma)
            # Never silently accept an optimization result that breaches volatility ceiling
            if est_vol <= max_volatility + 1e-4:
                weight_dict = {t: round(float(norm_w[i]), 6) for i, t in enumerate(tickers)}
                return OptimizationResult(
                    weights=weight_dict,
                    expected_return=round(est_ret, 6),
                    expected_volatility=round(est_vol, 6),
                    sharpe_ratio=round(sharpe_ratio(est_ret, est_vol), 4),
                    feasible=True,
                    solver_status=str(status),
                    message="Constrained optimization converged successfully.",
                )

    # Fallback: Minimum-variance safe allocation without return-chasing
    return _minimum_variance_fallback(
        tickers, categories, mu, sigma,
        max_single_asset_pct, max_equity_pct, max_volatility,
        min_liquidity_pct, allowed_categories, prohibited_assets,
        prior_status=str(status),
    )


def _minimum_variance_fallback(
    tickers: List[str],
    categories: Dict[str, str],
    mu: np.ndarray,
    sigma: np.ndarray,
    max_single_asset_pct: float,
    max_equity_pct: float,
    max_volatility: float,
    min_liquidity_pct: float,
    allowed_categories: List[str],
    prohibited_assets: List[str],
    prior_status: str,
) -> OptimizationResult:
    """Fallback to minimum-variance optimization when primary objective is infeasible."""
    n = len(tickers)
    w = cp.Variable(n)
    port_var = cp.quad_form(w, cp.psd_wrap(sigma))
    constraints = [cp.sum(w) == 1.0, w >= 0.0]

    equity_indices = []
    liquid_indices = []
    for i, t in enumerate(tickers):
        cat = categories.get(t, "")
        if t in prohibited_assets or cat not in allowed_categories:
            constraints.append(w[i] == 0.0)
        else:
            constraints.append(w[i] <= max_single_asset_pct)
        if cat == "equity":
            equity_indices.append(i)
        if cat == "liquid":
            liquid_indices.append(i)

    if equity_indices:
        constraints.append(cp.sum([w[i] for i in equity_indices]) <= max_equity_pct)
    if liquid_indices:
        constraints.append(cp.sum([w[i] for i in liquid_indices]) >= min_liquidity_pct)

    prob = cp.Problem(cp.Minimize(port_var), constraints)
    try:
        prob.solve(solver=cp.OSQP)
        if w.value is not None and prob.status in (cp.OPTIMAL, cp.OPTIMAL_INACCURATE):
            raw_w = np.maximum(np.asarray(w.value, dtype=float), 0.0)
            norm_w = raw_w / raw_w.sum()
            est_ret = portfolio_weighted_return(norm_w, mu)
            est_vol = portfolio_volatility(norm_w, sigma)
            feasible = est_vol <= max_volatility + 1e-4
            return OptimizationResult(
                weights={t: round(float(norm_w[i]), 6) for i, t in enumerate(tickers)},
                expected_return=round(est_ret, 6),
                expected_volatility=round(est_vol, 6),
                sharpe_ratio=round(sharpe_ratio(est_ret, est_vol), 4),
                feasible=feasible,
                solver_status=f"FALLBACK_MIN_VAR ({prior_status})",
                message="Used minimum-variance fallback allocation.",
            )
    except Exception:
        pass

    # Ultimate safe liquid-heavy fallback
    safe_weights = {t: 0.0 for t in tickers}
    eligible = [t for t in tickers if t not in prohibited_assets and categories.get(t, "") in allowed_categories]
    liquid = [t for t in eligible if categories.get(t, "") == "liquid"]
    if liquid:
        safe_weights[liquid[0]] = 1.0
    elif eligible:
        for t in eligible:
            safe_weights[t] = round(1.0 / len(eligible), 6)

    w_arr = np.array([safe_weights[t] for t in tickers], dtype=float)
    est_ret = portfolio_weighted_return(w_arr, mu)
    est_vol = portfolio_volatility(w_arr, sigma)
    return OptimizationResult(
        weights=safe_weights,
        expected_return=round(est_ret, 6),
        expected_volatility=round(est_vol, 6),
        sharpe_ratio=round(sharpe_ratio(est_ret, est_vol), 4),
        feasible=est_vol <= max_volatility + 1e-4,
        solver_status="SAFE_LIQUID_FALLBACK",
        message="Reverted to safe liquid fallback due to optimization infeasibility.",
    )


def generate_rebalancing_trades(
    current_holdings: Dict[str, float],
    target_weights: Dict[str, float],
    prices: Dict[str, float],
    total_portfolio_value: float,
    min_trade_value: float = 500.0,
) -> List[Tuple[str, str, float]]:
    """
    Generate ordered (ticker, side, quantity) rebalancing trades.
    SELL trades are emitted before BUY trades so cash is freed prior to purchases.
    """
    if total_portfolio_value <= 0:
        return []

    sells: List[Tuple[str, str, float]] = []
    buys: List[Tuple[str, str, float]] = []

    all_tickers = set(current_holdings.keys()) | set(target_weights.keys())
    for ticker in sorted(all_tickers):
        price = prices.get(ticker, 0.0)
        if price <= 0:
            continue
        cur_qty = current_holdings.get(ticker, 0.0)
        cur_val = cur_qty * price
        target_val = target_weights.get(ticker, 0.0) * total_portfolio_value
        diff_val = target_val - cur_val

        if abs(diff_val) < min_trade_value:
            continue

        if diff_val < 0:
            sell_qty = min(cur_qty, round(abs(diff_val) / price, 4))
            if sell_qty > 0:
                sells.append((ticker, "SELL", sell_qty))
        else:
            buy_qty = round(diff_val / price, 4)
            if buy_qty > 0:
                buys.append((ticker, "BUY", buy_qty))

    return sells + buys
