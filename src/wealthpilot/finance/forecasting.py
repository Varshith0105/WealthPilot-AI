"""Deterministic statistical & ML forecasting module for synthetic market data.

Clearly distinguishes historical observations from Ridge-regression forward
projections and reports out-of-sample evaluation metrics (RMSE, directional
accuracy) plus 95% empirical prediction intervals without fabricating confidence.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge


@dataclass
class AssetForecast:
    ticker: str
    asset_name: str
    category: str
    historical_price: float
    predicted_price: float
    lower_bound_price: float
    upper_bound_price: float
    horizon_days: int
    expected_return_pct: float
    annualized_expected_return_pct: float
    model_method: str
    rmse_pct: float
    directional_accuracy_pct: float
    sample_days: int
    prediction_timestamp: str
    data_source: str


def _build_lag_features(prices: pd.Series, horizon_days: int) -> tuple[np.ndarray, np.ndarray]:
    """Construct lagged return and volatility features for forward horizon return."""
    rets = prices.pct_change().fillna(0.0)
    r5 = prices.pct_change(5).fillna(0.0)
    r21 = prices.pct_change(21).fillna(0.0)
    vol21 = rets.rolling(21).std().fillna(rets.std() if len(rets) > 1 else 0.01)
    fwd_ret = prices.shift(-horizon_days) / prices - 1.0

    df = pd.DataFrame(
        {
            "r5": r5,
            "r21": r21,
            "vol21": vol21,
            "y": fwd_ret,
        }
    ).iloc[21:]
    valid = df.dropna()
    if len(valid) < 20:
        return np.empty((0, 3)), np.empty((0,))
    X = valid[["r5", "r21", "vol21"]].to_numpy(dtype=float)
    y = valid["y"].to_numpy(dtype=float)
    return X, y


def forecast_asset_prices(
    df_prices: pd.DataFrame,
    asset_metadata: Dict[str, Dict[str, Any]],
    horizon_days: int = 21,
    scenario: str = "normal",
) -> List[Dict[str, Any]]:
    """Generate Ridge-regression forward price forecasts with out-of-sample evaluation."""
    if df_prices.empty or len(df_prices) < 60:
        return []

    ts = datetime.now(timezone.utc).isoformat()
    forecasts: List[Dict[str, Any]] = []

    for ticker in df_prices.columns:
        series = df_prices[ticker].dropna()
        if len(series) < 60:
            continue

        latest_price = float(series.iloc[-1])
        meta = asset_metadata.get(ticker, {})
        asset_name = meta.get("name", ticker)
        category = meta.get("category", "unknown")

        X, y = _build_lag_features(series, horizon_days)
        if len(X) < 30:
            continue

        split = max(20, int(len(X) * 0.75))
        X_train, y_train = X[:split], y[:split]
        X_test, y_test = X[split:], y[split:]

        model = Ridge(alpha=10.0, random_state=42)
        model.fit(X_train, y_train)

        # Out-of-sample evaluation
        if len(X_test) > 0:
            preds_test = model.predict(X_test)
            residuals = y_test - preds_test
            rmse = float(np.sqrt(np.mean(residuals ** 2)))
            dir_acc = float(np.mean(np.sign(preds_test) == np.sign(y_test)) * 100.0)
        else:
            preds_train = model.predict(X_train)
            residuals = y_train - preds_train
            rmse = float(np.sqrt(np.mean(residuals ** 2)))
            dir_acc = 50.0

        # Refit on all available labeled windows for the forward prediction
        model.fit(X, y)
        rets = series.pct_change().fillna(0.0)
        latest_feat = np.array(
            [
                [
                    float(series.iloc[-1] / series.iloc[-6] - 1.0),
                    float(series.iloc[-1] / series.iloc[-22] - 1.0),
                    float(rets.tail(21).std()),
                ]
            ],
            dtype=float,
        )
        pred_ret = float(np.clip(model.predict(latest_feat)[0], -0.40, 0.40))
        pred_price = round(latest_price * (1.0 + pred_ret), 2)

        # Empirical 95% prediction interval from out-of-sample RMSE
        margin = 1.96 * rmse
        lower_price = round(max(0.01, latest_price * (1.0 + pred_ret - margin)), 2)
        upper_price = round(latest_price * (1.0 + pred_ret + margin), 2)
        ann_ret = ((1.0 + pred_ret) ** (252.0 / horizon_days) - 1.0) * 100.0

        forecasts.append(
            {
                "ticker": ticker,
                "asset_name": asset_name,
                "category": category,
                "historical_price": round(latest_price, 2),
                "predicted_price": pred_price,
                "lower_bound_price": lower_price,
                "upper_bound_price": upper_price,
                "horizon_days": horizon_days,
                "expected_return_pct": round(pred_ret * 100.0, 2),
                "annualized_expected_return_pct": round(ann_ret, 2),
                "model_method": "Ridge Regression (alpha=10.0) on 5D/21D lagged returns & 21D vol",
                "rmse_pct": round(rmse * 100.0, 2),
                "directional_accuracy_pct": round(dir_acc, 1),
                "sample_days": len(series),
                "prediction_timestamp": ts,
                "data_source": f"SYNTHETIC_MARKET_DATA ({scenario})",
            }
        )

    return forecasts
