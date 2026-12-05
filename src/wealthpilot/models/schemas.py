"""Pydantic v2 request and response schemas for WealthPilot AI API."""

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    database_connected: bool
    clients_count: int
    assets_count: int
    synthetic_data_notice: str = (
        "All market prices, client accounts, and portfolio returns are synthetic simulations."
    )


class ClientConstraintOut(BaseModel):
    max_single_asset_pct: float
    max_equity_pct: float
    max_volatility: float
    min_liquidity_pct: float
    allowed_categories: List[str]
    prohibited_assets: List[str]


class HoldingOut(BaseModel):
    asset_id: int
    ticker: str
    name: str
    category: str
    quantity: float
    avg_cost: float
    market_price: float
    market_value: float
    weight: float


class ClientSummaryOut(BaseModel):
    id: str
    name: str
    email: str
    risk_profile: str
    investment_horizon_years: int
    investment_objective: str
    initial_capital: float
    liquidity_requirement_pct: float
    portfolio_value: float
    cash_balance: float
    unrealized_return_pct: float
    annualized_volatility: float
    sharpe_ratio: float
    max_drawdown: float
    compliance_status: str


class ClientDetailOut(ClientSummaryOut):
    constraints: ClientConstraintOut
    holdings: List[HoldingOut]


class PaginatedClientsOut(BaseModel):
    items: List[ClientSummaryOut]
    total: int
    page: int
    page_size: int


class PortfolioOut(BaseModel):
    client_id: str
    client_name: str
    risk_profile: str
    cash_balance: float
    invested_value: float
    total_value: float
    unrealized_return_pct: float
    annualized_volatility: float
    sharpe_ratio: float
    max_drawdown: float
    compliance_status: str
    holdings: List[HoldingOut]
    category_allocation: Dict[str, float]
    target_allocation: Dict[str, float]


class TradeValidationRequest(BaseModel):
    client_id: str = Field(..., description="Client ID, e.g. WP-C001")
    ticker: str = Field(..., description="Asset ticker, e.g. EQ_US")
    side: str = Field(..., pattern="^(BUY|SELL)$")
    quantity: float = Field(..., gt=0)
    idempotency_key: Optional[str] = None
    execute_if_approved: bool = False


class RuleCheckResult(BaseModel):
    rule_code: str
    passed: bool
    message: str


class TradeValidationResponse(BaseModel):
    approved: bool
    decision: str
    client_id: str
    ticker: str
    side: str
    quantity: float
    estimated_price: float
    gross_amount: float
    transaction_cost: float
    net_amount: float
    rejection_reasons: List[str]
    rule_checks: List[RuleCheckResult]
    executed: bool = False
    trade_id: Optional[str] = None


class TradeOut(BaseModel):
    id: str
    idempotency_key: str
    client_id: str
    ticker: str
    asset_name: str
    side: str
    quantity: float
    price: float
    gross_amount: float
    transaction_cost: float
    net_amount: float
    status: str
    compliance_decision: str
    rejection_reason: Optional[str]
    simulation_id: Optional[str]
    created_at: datetime


class AuditLogOut(BaseModel):
    id: int
    event_type: str
    client_id: Optional[str]
    actor: str
    action: str
    outcome: str
    payload_hash: str
    previous_hash: str
    details: str
    created_at: datetime


class AgentRunRequest(BaseModel):
    client_id: str = "WP-C001"
    scenario: str = "normal"
    execute_trades: bool = False


class AgentExecutionOut(BaseModel):
    id: int
    run_id: str
    client_id: Optional[str]
    agent_name: str
    status: str
    task_description: str
    output_summary: str
    error_message: Optional[str]
    duration_ms: float
    created_at: datetime


class SimulationRunRequest(BaseModel):
    scenario: str = Field(
        default="normal",
        pattern="^(normal|bull|bear|high_volatility|rate_shock|credit_deterioration|liquidity_stress|correlated_decline)$",
    )
    seed: int = Field(default=42, ge=1, le=999999)
    months: int = Field(default=24, ge=1, le=36)
    num_clients: int = Field(default=50, ge=1, le=50)


class SimulationMonthOut(BaseModel):
    month: int
    total_aum: float
    monthly_return_pct: float
    cumulative_return_pct: float
    portfolio_volatility: float
    sharpe_ratio: float
    max_drawdown: float
    trades_executed: int
    trades_rejected: int
    regime: str


class SimulationOut(BaseModel):
    id: str
    scenario: str
    seed: int
    months: int
    num_clients: int
    status: str
    total_trades_executed: int
    total_trades_rejected: int
    compliance_violations: int
    initial_aum: float
    final_aum: float
    duration_seconds: float
    created_at: datetime


class DashboardSummaryOut(BaseModel):
    total_aum: float
    total_portfolio_value: float
    overall_return_pct: float
    active_clients: int
    compliance_violations: int
    total_validations: int
    approved_trades: int
    rejected_trades: int
    client_distribution: Dict[str, int] = Field(default_factory=dict)
    category_allocation: Dict[str, float]
    performance_series: List[Dict[str, Any]]
    recent_activity: List[Dict[str, Any]]
    agent_statuses: List[Dict[str, Any]]
    synthetic_data_label: str = "SYNTHETIC SIMULATION DATA"


class UserProfileOut(BaseModel):
    user_key: str
    display_name: str
    role_title: str
    initials: str
    updated_at: datetime


class UserProfileUpdate(BaseModel):
    display_name: str = Field(..., min_length=1, max_length=120)
    role_title: Optional[str] = Field(default=None, max_length=120)
