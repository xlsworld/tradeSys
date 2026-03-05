/**
 * API 响应标准格式
 */
export interface ApiResponse<T = unknown> {
  code: number
  message: string
  data: T
}

/**
 * 策略汇总数据
 */
export interface StrategySummary {
  total_pnl: number
  win_rate: number
  total_trades: number
  sharpe_ratio: number
  strategies: StrategyInfo[]
}

export interface StrategyInfo {
  name: string
  symbol: string
  total_pnl: number
  win_rate: number
  total_trades: number
}

/**
 * 成交记录
 */
export interface Trade {
  id: number
  trade_id: string
  vt_symbol: string
  direction: 'LONG' | 'SHORT'
  offset: 'OPEN' | 'CLOSE'
  price: number
  volume: number
  trade_time: string
  pnl: number
  commission: number
}

/**
 * 持仓数据
 */
export interface Position {
  vt_symbol: string
  direction: 'LONG' | 'SHORT'
  volume: number
  open_price: number
  current_price: number
  unrealized_pnl: number
}

export interface PositionsResponse {
  positions: Position[]
}

/**
 * 权益曲线数据点
 */
export interface EquityPoint {
  index?: number
  date?: string
  equity: number
}

/**
 * 每日盈亏数据点
 */
export interface DailyPnl {
  date: string
  pnl: number
}

/**
 * 回测结果
 */
export interface BacktestResult {
  id: number
  strategy_name: string
  vt_symbol: string
  start_date: string
  end_date: string
  initial_capital: number
  final_capital: number
  total_return: number
  total_return_pct: number
  total_trades: number
  win_trades: number
  loss_trades: number
  win_rate: number
  profit_loss_ratio: number
  max_drawdown: number
  sharpe_ratio: number
  buy_hold_return: number
  excess_return: number
  equity_curve?: EquityPoint[]
  price_curve?: PricePoint[]
  trade_pairs?: TradePair[]
  created_at?: string
}

export interface PricePoint {
  date: string
  price: number
  close?: number
}

/**
 * 开平仓配对明细
 */
export interface TradePair {
  entry_date: string
  exit_date: string
  direction: 'LONG' | 'SHORT'
  entry_action: string
  entry_price: number
  exit_price: number
  volume: number
  profit: number
  profit_pct: number
  exit_type: string
  holding_days: number
  symbol?: string
  symbol_name?: string
}

/**
 * 交易明细（旧版，保留兼容）
 */
export interface TradeRecord {
  entry_date: string
  exit_date: string
  entry_price: number
  exit_price: number
  profit: number
  profit_pct: number
  exit_type: 'TAKE_PROFIT' | 'INITIAL_STOP' | 'TRAILING_STOP'
  holding_days: number
}

/**
 * 信号记录
 */
export interface Signal {
  date: string
  type: 'D_DAY' | 'C_DAY' | 'ENTRY' | 'EXIT' | 'TAKE_PROFIT' | 'STOP_LOSS'
  price: number
  message?: string
}

/**
 * 交易信号
 */
export interface TradeSignal {
  symbol: string
  name: string
  exchange: string
  date: string
  signal_type: string
  direction: 'LONG' | 'SHORT'
  price: number
  stop_price: number
  stop_distance: number
  stop_loss_per_lot: number
  volume: number
  atr: number
  ma40: number
  multiplier: number
}

export interface SignalScanResult {
  signals: TradeSignal[]
  scan_time: string
  cached: boolean
  strategy: string
  total_symbols: number
  signal_count: number
}

/**
 * 图表配置
 */
export interface ChartOptions {
  title?: string
  color?: string
  areaColor?: string
  showArea?: boolean
}
