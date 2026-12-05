"""Deterministic financial mathematics and portfolio risk metrics."""

from typing import Dict, Iterable, List, Tuple

import numpy as np
import pandas as pd


RISK_FREE_RATE = 0.03  # 3.0% annualized risk-free benchmark
TRADING_DAYS_PER_YEAR = 252


def compute_daily_returns(prices: pd.DataFrame) -> pd.DataFrame:
    """Compute simple daily percentage returns from a price DataFrame."""
    if prices.empty or len(prices) < 2:
        return pd.DataFrame(columns=prices.columns)
    return prices.pct_change().dropna(how="all").fillna(0.0)


def compute_monthly_returns(prices: pd.DataFrame) -> pd.DataFrame:
    """Resample prices to month-end and compute monthly returns."""
    if prices.empty or len(prices) < 2:
        return pd.DataFrame(columns=prices.columns)
    df = prices.copy()
    if not isinstance(df.index, pd.DatetimeIndex):
        df.index = pd.to_datetime(df.index)
    monthly = df.resample("ME").last()
    return monthly.pct_change().dropna(how="all").fillna(0.0)


def compute_expected_annual_returns(daily_returns: pd.DataFrame) -> pd.Series:
    """Compute annualized expected returns from daily returns."""
    if daily_returns.empty:
        return pd.Series(dtype=float)
    return daily_returns.mean() * TRADING_DAYS_PER_YEAR


def compute_covariance_matrix(daily_returns: pd.DataFrame) -> pd.DataFrame:
    """Compute annualized covariance matrix with PSD eigenvalue regularization."""
    if daily_returns.empty or len(daily_returns) < 2:
        cols = daily_returns.columns
        return pd.DataFrame(np.eye(len(cols)) * 1e-4, index=cols, columns=cols)

    cov = daily_returns.cov() * TRADING_DAYS_PER_YEAR
    vals = cov.to_numpy(dtype=float)
    # Symmetrize and enforce positive semi-definite floor for numerical stability
    vals = 0.5 * (vals + vals.T)
    eigvals, eigvecs = np.linalg.eigh(vals)
    eigvals = np.maximum(eigvals, 1e-6)
    psd = eigvecs @ np.diag(eigvals) @ eigvecs.T
    return pd.DataFrame(psd, index=cov.index, columns=cov.columns)


def portfolio_weighted_return(weights: np.ndarray, expected_returns: np.ndarray) -> float:
    """Compute expected portfolio return w^T mu."""
    return float(np.dot(weights, expected_returns))


def portfolio_volatility(weights: np.ndarray, cov_matrix: np.ndarray) -> float:
    """Compute annualized portfolio volatility sqrt(w^T Sigma w)."""
    var = float(weights.T @ cov_matrix @ weights)
    return float(np.sqrt(max(var, 0.0)))


def sharpe_ratio(
    portfolio_return: float,
    volatility: float,
    risk_free_rate: float = RISK_FREE_RATE,
) -> float:
    """Compute Sharpe ratio safely handling near-zero volatility."""
    if volatility <= 1e-8:
        return 0.0
    return float((portfolio_return - risk_free_rate) / volatility)


def max_drawdown(equity_curve: Iterable[float]) -> float:
    """Compute maximum peak-to-trough drawdown as a negative fraction (e.g. -0.12)."""
    arr = np.asarray(list(equity_curve), dtype=float)
    if arr.size < 2:
        return 0.0
    running_max = np.maximum.accumulate(arr)
    # Guard against zero running max
    safe_max = np.where(running_max > 0, running_max, 1.0)
    drawdowns = (arr - safe_max) / safe_max
    return float(np.min(drawdowns))


def transaction_cost(gross_amount: float, bps: float = 10.0) -> float:
    """Compute transaction cost in currency units from basis points."""
    return float(round(abs(gross_amount) * (bps / 10_000.0), 4))


def portfolio_valuation(
    cash_balance: float,
    holdings: List[Tuple[float, float]],
) -> Tuple[float, float]:
    """Compute (invested_value, total_value) from cash and (quantity, price) pairs."""
    invested = sum(max(q, 0.0) * max(p, 0.0) for q, p in holdings)
    return round(invested, 2), round(cash_balance + invested, 2)


def detect_market_regime(daily_returns: pd.DataFrame) -> str:
    """Classify current market regime from recent equity returns and volatility."""
    if daily_returns.empty or len(daily_returns) < 20:
        return "NORMAL"
    recent = daily_returns.tail(21)
    port_ret = recent.mean(axis=1)
    ann_ret = float(port_ret.mean() * TRADING_DAYS_PER_YEAR)
    ann_vol = float(port_ret.std() * np.sqrt(TRADING_DAYS_PER_YEAR))

    if ann_vol > 0.22:
        return "HIGH_VOLATILITY"
    if ann_ret > 0.12:
        return "BULL"
    if ann_ret < -0.08:
        return "BEAR"
    return "NORMAL"
