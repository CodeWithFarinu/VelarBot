export interface AccountInfo {
  balance: number;
  equity: number;
  margin?: number;
  free_margin?: number;
  currency?: string;
}

export interface PnLOverview {
  trades: number;
  win_rate: number;
  net: number;
  today: number;
}

export interface PipelineStage {
  status: "ok" | "error" | "down" | "paused" | "idle" | string;
  detail?: string;
  ms?: number | null;
  at?: string;
}

export interface ReversalAlert {
  detected: boolean;
  severity: "NONE" | "WARNING" | "CRITICAL" | string;
  score: number;
  peak_r?: number;
  current_r?: number;
  reason?: string;
}

export interface OpenPosition {
  ticket: number;
  symbol: string;
  direction: "LONG" | "SHORT" | "BUY" | "SELL" | number;
  volume: number;
  entry_price: number;
  profit?: number;
  sl?: number;
  tp?: number;
  magic?: number;
  comment?: string;
  reversal?: ReversalAlert;
}

export interface TradeHistoryItem {
  ticket?: number;
  close_time: string;
  open_time?: string | null;
  symbol: string;
  direction: string;
  volume: number;
  profit?: number;
  profit_total?: number;
  entry_price?: number | null;
  close_price?: number | null;
  exit_price?: number | null;
  strategy?: string;
  exit_reason?: string;
  r_multiple?: number | null;
  duration_sec?: number | null;
  outcome?: string;
  source?: string;
  magic?: number;
  comment?: string;
  initiation_reason?: string;
  loss_diagnosis?: string | null;
  loss_diagnosis_details?: string | null;
}

export interface SpeedStats {
  n: number;
  avg: number;
  p95: number;
  max: number;
}

export interface OrderSpeed {
  symbol: string;
  ms: number;
  requested: number | string;
  filled: number | string;
  slippage: number | string;
}

export interface SpeedData {
  stats?: Record<string, SpeedStats>;
  orders?: OrderSpeed[];
}

export interface RegimeData {
  risk_on: number;
  volatility: number;
  score: number;
}

export interface StrategyConfig {
  global_enabled?: Record<string, boolean>;
  fundamental_weight?: number;
  min_regime_score?: number;
}

export interface BotState {
  app: string;
  version: string;
  auth: boolean;
  running: boolean;
  paused: boolean;
  uptime: number;
  restarts: number;
  hb_age: number | null;
  stages: Record<string, PipelineStage>;
  cycle?: number;
  positions: OpenPosition[];
  account: AccountInfo;
  pnl: PnLOverview;
  history?: TradeHistoryItem[];
  speed?: SpeedData;
  strategies?: StrategyConfig;
  available_strategies?: string[];
  regime?: RegimeData;
}

export interface DayMetric {
  date: string;
  net: number;
}

export interface AnalyticsSummary {
  net_profit: number;
  return_pct: number | null;
  trades: number;
  wins: number;
  losses: number;
  breakeven: number;
  win_rate: number;
  profit_factor: number | null;
  profit_factor_infinite?: boolean;
  expectancy: number;
  payoff_ratio: number | null;
  avg_r: number | null;
  r_trades?: number;
  max_drawdown: number;
  max_drawdown_pct: number;
  recovery_factor: number | null;
  sharpe_ratio: number | null;
  sortino_ratio: number | null;
  largest_loss: number;
  avg_loss: number;
  max_consecutive_losses: number;
  worst_day: DayMetric | null;
  avg_win: number;
  largest_win: number;
  max_consecutive_wins: number;
  best_day: DayMetric | null;
  avg_duration_sec: number;
  total_volume: number;
  total_commission: number;
  total_fees: number;
  total_swap: number;
  trading_days: number;
  winning_days: number;
  avg_daily_pnl: number;
  start_balance: number;
  end_balance: number;
}

export interface BreakdownRow {
  key: string | number;
  trades: number;
  wins: number;
  losses: number;
  win_rate: number;
  net: number;
  profit_factor: number | null;
  avg_net: number;
  avg_r: number | null;
  volume: number;
}

export interface EquityPoint {
  t: string;
  balance: number;
  drawdown_pct: number;
}

export interface DailyPoint {
  date: string;
  net: number;
}

export interface FilterOptions {
  symbol?: string[];
  strategy?: string[];
  exit_reason?: string[];
}

export interface AnalyticsReport {
  summary: AnalyticsSummary;
  breakdowns: Record<string, BreakdownRow[]>;
  equity: EquityPoint[];
  daily: DailyPoint[];
  options: FilterOptions;
  account: AccountInfo;
  broker_time: string;
}

export interface TradeItem {
  ticket?: number;
  open_time?: string | null;
  close_time: string;
  symbol: string;
  direction: string;
  strategy: string;
  volume: number;
  entry_price: number | null;
  exit_price: number | null;
  close_price?: number | null;
  net: number;
  profit?: number;
  r_multiple: number | null;
  duration_sec: number;
  exit_reason: string;
  outcome?: string;
  source?: string;
  magic?: number;
  comment?: string;
  initiation_reason?: string;
  loss_diagnosis?: string | null;
  loss_diagnosis_details?: string | null;
}

export interface PaginatedTrades {
  items: TradeItem[];
  total: number;
  page: number;
  pages: number;
  page_size: number;
}

export interface Candle {
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume?: number;
}

export interface PatternPoint {
  index?: number;
  time: number;
  price: number;
  role?: string;
}

export interface PatternLine {
  color?: string;
  width?: number;
  style?: "solid" | "dashed";
  points: { index?: number; time: number; price: number }[];
}

export interface PatternOccurrence {
  id: string;
  pattern: string;
  symbol?: string;
  timeframe?: string;
  confirmation_time?: number;
  confidence?: number;
  outcome?: string;
  r_multiple?: number | null;
  target?: number | null;
  invalidation?: number | null;
  direction?: string;
  status?: string;
  lines?: PatternLine[];
  points?: PatternPoint[];
}

export interface PatternSummary {
  trades?: number;
  win_rate_pct?: number;
  net_r?: number;
}

export interface BacktestResponse {
  candles: Candle[];
  occurrences: PatternOccurrence[];
  summary: PatternSummary;
}

export interface LivePatternData {
  candles: Candle[];
  patterns: PatternOccurrence[];
  bars: number;
}

export interface Mt5SymbolItem {
  name: string;
  description: string;
  visible: boolean;
  trade_mode?: number;
  path?: string;
}
