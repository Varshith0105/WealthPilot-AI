export interface ClientSummary {
  id: string;
  name: string;
  email: string;
  risk_profile: "conservative" | "moderate" | "aggressive";
  investment_horizon_years: number;
  investment_objective: string;
  initial_capital: number;
  liquidity_requirement_pct: number;
  portfolio_value: number;
  cash_balance: number;
  unrealized_return_pct: number;
  annualized_volatility: number;
  sharpe_ratio: number;
  max_drawdown: number;
  compliance_status: string;
}

export interface Holding {
  asset_id: number;
  ticker: string;
  name: string;
  category: string;
  quantity: number;
  avg_cost: number;
  market_price: number;
  market_value: number;
  weight: number;
}

export interface ClientConstraints {
  max_single_asset_pct: number;
  max_equity_pct: number;
  max_volatility: number;
  min_liquidity_pct: number;
  allowed_categories: string[];
  prohibited_assets: string[];
}

export interface ClientDetail extends ClientSummary {
  constraints: ClientConstraints;
  holdings: Holding[];
}

export interface PaginatedClients {
  items: ClientSummary[];
  total: number;
  page: number;
  page_size: number;
}

export interface PortfolioDetail {
  client_id: string;
  client_name: string;
  risk_profile: string;
  cash_balance: number;
  invested_value: number;
  total_value: number;
  unrealized_return_pct: number;
  annualized_volatility: number;
  sharpe_ratio: number;
  max_drawdown: number;
  compliance_status: string;
  holdings: Holding[];
  category_allocation: Record<string, number>;
  target_allocation: Record<string, number>;
}

export interface DashboardSummary {
  total_aum: number;
  total_portfolio_value: number;
  overall_return_pct: number;
  active_clients: number;
  compliance_violations: number;
  total_validations: number;
  approved_trades: number;
  rejected_trades: number;
  client_distribution?: Record<string, number>;
  category_allocation: Record<string, number>;
  performance_series: Array<{
    label: string;
    month: number;
    portfolio_value: number;
    return_pct: number;
    regime: string;
  }>;
  recent_activity: Array<{
    id: number;
    event_type: string;
    client_id: string | null;
    actor: string;
    action: string;
    outcome: string;
    created_at: string;
  }>;
  agent_statuses: Array<{
    agent_name: string;
    status: string;
    last_task: string;
    output_summary: string;
    duration_ms: number;
    last_run: string | null;
  }>;
  synthetic_data_label: string;
}

export interface RuleCheck {
  rule_code: string;
  passed: boolean;
  message: string;
}

export interface TradeValidationResponse {
  approved: boolean;
  decision: string;
  client_id: string;
  ticker: string;
  side: string;
  quantity: number;
  estimated_price: number;
  gross_amount: number;
  transaction_cost: number;
  net_amount: number;
  rejection_reasons: string[];
  rule_checks: RuleCheck[];
  executed: boolean;
  trade_id: string | null;
}

export interface TradeRecord {
  id: string;
  idempotency_key: string;
  client_id: string;
  ticker: string;
  asset_name: string;
  side: string;
  quantity: number;
  price: number;
  gross_amount: number;
  transaction_cost: number;
  net_amount: number;
  status: string;
  compliance_decision: string;
  rejection_reason: string | null;
  simulation_id: string | null;
  created_at: string;
}

export interface SimulationRecord {
  id: string;
  scenario: string;
  seed: number;
  months: number;
  num_clients: number;
  status: string;
  total_trades_executed: number;
  total_trades_rejected: number;
  compliance_violations: number;
  initial_aum: number;
  final_aum: number;
  duration_seconds: number;
  created_at: string;
}

export interface SimulationMonth {
  month: number;
  total_aum: number;
  monthly_return_pct: number;
  cumulative_return_pct: number;
  portfolio_volatility: number;
  sharpe_ratio: number;
  max_drawdown: number;
  trades_executed: number;
  trades_rejected: number;
  regime: string;
}

export interface UserProfile {
  user_key: string;
  display_name: string;
  role_title: string;
  initials: string;
  updated_at: string;
}
