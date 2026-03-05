#!/usr/bin/env python3
"""
DC EZ Money Sniper 策略回测脚本
使用 market_data 模块获取行情数据，模拟日线级别回测，
将结果写入 dashboard 数据库。

完全对齐 dc_ez_money_sniper.py 策略状态机逻辑：
- 状态机：WAITING_D -> WAITING_C -> STAGE_1 -> STAGE_2 -> STAGE_3 -> DORMANT
- D日失效后当天立即检查降级D
- DC假死复活机制（4天内收5→2天观察→突破K线高点复活）
- 加速K线止盈
- 123结构止盈4档
- 波幅定性（长一>=15% / 短一<15%）影响3阶段操作
- 失败减仓（100%/70%/50%）
- 节奏点控制（反突≤1次、正突≤2次）
- 月线趋势过滤：仅在月线出D日且MA40之上的品种上交易
- 保证金水平控制：总保证金占比不超过80%
"""

import sys
import json
import numpy as np
import pandas as pd
from pathlib import Path
from datetime import datetime, date, timedelta
from typing import Dict, List, Optional, Tuple
from enum import Enum

# 项目路径
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "trading"))
sys.path.insert(0, str(PROJECT_ROOT / "dashboard" / "backend"))

from market_data import MarketData


# ==================== 合约参数配置 ====================
SYMBOL_CONFIG = {
    # ---- 大连商品交易所 (DCE) ----
    "JM": {
        "name": "焦煤",
        "exchange": "DCE",
        "ts_code_fmt": "JM.DCE",
        "contract_multiplier": 60,
        "price_tick": 0.5,
        "rate": 0.0001,
        "slippage": 0.5,
        "margin_rate": 0.15,
    },
    "I": {
        "name": "铁矿石",
        "exchange": "DCE",
        "ts_code_fmt": "I.DCE",
        "contract_multiplier": 100,
        "price_tick": 0.5,
        "rate": 0.0001,
        "slippage": 0.5,
        "margin_rate": 0.15,
    },
    "P": {
        "name": "棕榈油",
        "exchange": "DCE",
        "ts_code_fmt": "P.DCE",
        "contract_multiplier": 10,
        "price_tick": 2,
        "rate": 2.5 / 100000,
        "slippage": 2,
        "margin_rate": 0.10,
    },
    "Y": {
        "name": "豆油",
        "exchange": "DCE",
        "ts_code_fmt": "Y.DCE",
        "contract_multiplier": 10,
        "price_tick": 2,
        "rate": 2.5 / 100000,
        "slippage": 2,
        "margin_rate": 0.10,
    },
    "EB": {
        "name": "苯乙烯",
        "exchange": "DCE",
        "ts_code_fmt": "EB.DCE",
        "contract_multiplier": 5,
        "price_tick": 1,
        "rate": 3 / 100000,
        "slippage": 1,
        "margin_rate": 0.12,
    },
    "M": {
        "name": "豆粕",
        "exchange": "DCE",
        "ts_code_fmt": "M.DCE",
        "contract_multiplier": 10,
        "price_tick": 1,
        "rate": 1.5 / 100000,
        "slippage": 1,
        "margin_rate": 0.10,
    },
    "A": {
        "name": "豆一",
        "exchange": "DCE",
        "ts_code_fmt": "A.DCE",
        "contract_multiplier": 10,
        "price_tick": 1,
        "rate": 2 / 100000,
        "slippage": 1,
        "margin_rate": 0.10,
    },
    # ---- 上海期货交易所 (SHFE) ----
    "HC": {
        "name": "热卷",
        "exchange": "SHF",
        "ts_code_fmt": "HC.SHF",
        "contract_multiplier": 10,
        "price_tick": 1,
        "rate": 0.0001,
        "slippage": 1,
        "margin_rate": 0.10,
    },
    "RU": {
        "name": "橡胶",
        "exchange": "SHF",
        "ts_code_fmt": "RU.SHF",
        "contract_multiplier": 10,
        "price_tick": 5,
        "rate": 0.000045,
        "slippage": 5,
        "margin_rate": 0.12,
    },
    "SP": {
        "name": "纸浆",
        "exchange": "SHF",
        "ts_code_fmt": "SP.SHF",
        "contract_multiplier": 10,
        "price_tick": 2,
        "rate": 0.0001,
        "slippage": 2,
        "margin_rate": 0.10,
    },
    "SS": {
        "name": "不锈钢",
        "exchange": "SHF",
        "ts_code_fmt": "SS.SHF",
        "contract_multiplier": 5,
        "price_tick": 5,
        "rate": 0.0001,
        "slippage": 5,
        "margin_rate": 0.10,
    },
    "AL": {
        "name": "沪铝",
        "exchange": "SHF",
        "ts_code_fmt": "AL.SHF",
        "contract_multiplier": 5,
        "price_tick": 5,
        "rate": 3 / 100000,
        "slippage": 5,
        "margin_rate": 0.12,
    },
    "ZN": {
        "name": "沪锌",
        "exchange": "SHF",
        "ts_code_fmt": "ZN.SHF",
        "contract_multiplier": 5,
        "price_tick": 5,
        "rate": 3 / 100000,
        "slippage": 5,
        "margin_rate": 0.12,
    },
    "SN": {
        "name": "沪锡",
        "exchange": "SHF",
        "ts_code_fmt": "SN.SHF",
        "contract_multiplier": 1,
        "price_tick": 10,
        "rate": 3 / 100000,
        "slippage": 10,
        "margin_rate": 0.15,
    },
    "CU": {
        "name": "沪铜",
        "exchange": "SHF",
        "ts_code_fmt": "CU.SHF",
        "contract_multiplier": 5,
        "price_tick": 10,
        "rate": 0.00005,
        "slippage": 10,
        "margin_rate": 0.12,
    },
    "AU": {
        "name": "沪金",
        "exchange": "SHF",
        "ts_code_fmt": "AU.SHF",
        "contract_multiplier": 1000,
        "price_tick": 0.02,
        "rate": 0.00005,
        "slippage": 0.02,
        "margin_rate": 0.10,
    },
    "AO": {
        "name": "氧化铝",
        "exchange": "SHF",
        "ts_code_fmt": "AO.SHF",
        "contract_multiplier": 20,
        "price_tick": 1,
        "rate": 0.0001,
        "slippage": 1,
        "margin_rate": 0.12,
    },
    # ---- 郑州商品交易所 (ZCE) ----
    "OI": {
        "name": "菜油",
        "exchange": "ZCE",
        "ts_code_fmt": "OI.ZCE",
        "contract_multiplier": 10,
        "price_tick": 1,
        "rate": 2 / 100000,
        "slippage": 1,
        "margin_rate": 0.10,
    },
    "SR": {
        "name": "白糖",
        "exchange": "ZCE",
        "ts_code_fmt": "SR.ZCE",
        "contract_multiplier": 10,
        "price_tick": 1,
        "rate": 3 / 100000,
        "slippage": 1,
        "margin_rate": 0.10,
    },
    "TA": {
        "name": "PTA",
        "exchange": "ZCE",
        "ts_code_fmt": "TA.ZCE",
        "contract_multiplier": 5,
        "price_tick": 2,
        "rate": 3 / 100000,
        "slippage": 2,
        "margin_rate": 0.10,
    },
    "SA": {
        "name": "纯碱",
        "exchange": "ZCE",
        "ts_code_fmt": "SA.ZCE",
        "contract_multiplier": 20,
        "price_tick": 1,
        "rate": 0.0001,
        "slippage": 1,
        "margin_rate": 0.10,
    },
    "SH": {
        "name": "烧碱",
        "exchange": "ZCE",
        "ts_code_fmt": "SH.ZCE",
        "contract_multiplier": 30,
        "price_tick": 1,
        "rate": 0.0001,
        "slippage": 1,
        "margin_rate": 0.10,
    },
    "RM": {
        "name": "菜粕",
        "exchange": "ZCE",
        "ts_code_fmt": "RM.ZCE",
        "contract_multiplier": 10,
        "price_tick": 1,
        "rate": 1.5 / 100000,
        "slippage": 1,
        "margin_rate": 0.10,
    },
    "CF": {
        "name": "棉花",
        "exchange": "ZCE",
        "ts_code_fmt": "CF.ZCE",
        "contract_multiplier": 5,
        "price_tick": 5,
        "rate": 4.3 / 100000,
        "slippage": 5,
        "margin_rate": 0.10,
    },
    "AP": {
        "name": "苹果",
        "exchange": "ZCE",
        "ts_code_fmt": "AP.ZCE",
        "contract_multiplier": 10,
        "price_tick": 1,
        "rate": 5 / 100000,
        "slippage": 1,
        "margin_rate": 0.10,
    },
    # ---- 中国金融期货交易所 (CFFEX) ----
    "TL": {
        "name": "30年国债",
        "exchange": "CFX",
        "ts_code_fmt": "TL.CFX",
        "contract_multiplier": 10000,
        "price_tick": 0.01,
        "rate": 3 / 1000000,
        "slippage": 0.01,
        "margin_rate": 0.03,
    },
    "IH": {
        "name": "上证50",
        "exchange": "CFX",
        "ts_code_fmt": "IH.CFX",
        "contract_multiplier": 300,
        "price_tick": 0.2,
        "rate": 0.000023,
        "slippage": 0.2,
        "margin_rate": 0.15,
    },
    "IC": {
        "name": "中证500",
        "exchange": "CFX",
        "ts_code_fmt": "IC.CFX",
        "contract_multiplier": 200,
        "price_tick": 0.2,
        "rate": 0.000023,
        "slippage": 0.2,
        "margin_rate": 0.15,
    },
    "IM": {
        "name": "中证1000",
        "exchange": "CFX",
        "ts_code_fmt": "IM.CFX",
        "contract_multiplier": 200,
        "price_tick": 0.2,
        "rate": 0.000023,
        "slippage": 0.2,
        "margin_rate": 0.15,
    },
    # ---- 广州期货交易所 (GFEX) ----
    "LC": {
        "name": "碳酸锂",
        "exchange": "GFE",
        "ts_code_fmt": "LC.GFE",
        "contract_multiplier": 1,
        "price_tick": 50,
        "rate": 0.0001,
        "slippage": 50,
        "margin_rate": 0.14,
    },
}


# ==================== 月线趋势过滤 ====================

def resample_daily_to_monthly(df: pd.DataFrame) -> pd.DataFrame:
    """将日线数据聚合为月线数据"""
    df = df.copy()
    df['trade_date_dt'] = pd.to_datetime(df['trade_date'].astype(str))
    df['year_month'] = df['trade_date_dt'].dt.to_period('M')

    monthly = df.groupby('year_month').agg({
        'open': 'first',
        'high': 'max',
        'low': 'min',
        'close': 'last',
        'trade_date': 'last',
    }).reset_index()

    monthly = monthly.sort_values('trade_date').reset_index(drop=True)
    return monthly


def check_monthly_trend(monthly_df: pd.DataFrame, direction: str = "LONG",
                        ma_window: int = 40, breakout_window: int = 10) -> bool:
    """
    检查月线是否出趋势：
    1. 月线出D日：最新月收盘价 >= 过去N月最高价（做多）
    2. 月线在MA40之上（做多）/ MA40之下（做空）

    注意：月线MA40需要至少40个月数据，如果不足则使用可用数据计算MA
    """
    if monthly_df.empty or len(monthly_df) < 3:
        return False

    closes = monthly_df['close'].values.astype(float)
    highs = monthly_df['high'].values.astype(float)
    lows = monthly_df['low'].values.astype(float)

    # MA40（月线），如果数据不足40个月则用全部可用数据
    actual_ma_window = min(ma_window, len(closes) - 1)
    if actual_ma_window < 5:
        return False
    ma40 = np.mean(closes[-actual_ma_window - 1:-1])  # 不含当月

    last_close = closes[-1]

    # 10月最高/最低（不含当月）
    actual_breakout = min(breakout_window, len(highs) - 1)
    if actual_breakout < 2:
        return False

    if direction == "LONG":
        h_n = np.max(highs[-actual_breakout - 1:-1])
        is_d_day = last_close >= h_n
        is_above_ma = last_close > ma40
        return is_d_day and is_above_ma
    else:
        l_n = np.min(lows[-actual_breakout - 1:-1])
        is_d_day = last_close <= l_n
        is_below_ma = last_close < ma40
        return is_d_day and is_below_ma


def get_monthly_trend_symbols(md, symbols_config: dict,
                              check_date: str,
                              lookback_months: int = 60) -> dict:
    """
    扫描所有品种，返回月线出趋势的品种及方向。
    返回: {symbol: {"direction": "LONG"/"SHORT", "name": ...}, ...}

    check_date: 检查日期(YYYYMMDD)，会获取之前 lookback_months 个月的数据
    """
    from datetime import datetime as dt

    check_dt = dt.strptime(str(check_date)[:8], "%Y%m%d")
    # 往前取足够多的月数据用于计算月线MA40
    start_dt = check_dt - timedelta(days=lookback_months * 31)
    start_str = start_dt.strftime("%Y%m%d")

    trend_symbols = {}

    for symbol, config in symbols_config.items():
        ts_code = config["ts_code_fmt"]
        try:
            df = md.get_daily(ts_code, start=start_str, end=check_date)
        except Exception:
            continue

        if df.empty or len(df) < 60:
            continue

        monthly = resample_daily_to_monthly(df)

        # 检查做多趋势
        if check_monthly_trend(monthly, direction="LONG"):
            trend_symbols[symbol] = {
                "direction": "LONG",
                "name": config["name"],
                "ts_code": ts_code,
            }
        # 检查做空趋势
        elif check_monthly_trend(monthly, direction="SHORT"):
            trend_symbols[symbol] = {
                "direction": "SHORT",
                "name": config["name"],
                "ts_code": ts_code,
            }

    return trend_symbols


# ==================== 策略回测引擎 ====================

class DCBacktestEngine:
    """
    DC EZ Money Sniper 日线级别回测引擎
    完全对齐 dc_ez_money_sniper.py 策略状态机逻辑
    """

    def __init__(
        self,
        capital: float = 1000000.0,
        contract_multiplier: float = 10.0,
        rate: float = 0.0001,
        slippage: float = 1.0,
        price_tick: float = 1.0,
        vt_symbol: str = "",
        # 策略参数
        ma_window: int = 40,
        ma5_window: int = 5,
        breakout_window: int = 10,
        atr_window: int = 14,
        boll_window: int = 10,
        boll_std: float = 1.0,
        risk_per_trade: float = 0.01,
        initial_stop_atr: float = 0.7,
        breakeven_trigger_atr: float = 1.5,
        add_position_min_atr: float = 1.0,
        zheng_tu_advantage_atr: float = 0.2,
        # 新增参数（对齐策略文件）
        long_one_threshold: float = 15.0,
        dc_observe_days: int = 4,
        dc_revive_days: int = 2,
        stage3_short_max_attempts: int = 3,
        stage3_long_max_attempts: int = 2,
        stage3_consolidation_days: int = 10,
        accel_k_min_gain: float = 10.0,
        profit_tier_1: float = 10.0,
        profit_tier_2: float = 20.0,
        profit_tier_3: float = 30.0,
        # 保证金控制
        margin_rate: float = 0.10,
        max_margin_ratio: float = 0.80,
        # 月线趋势过滤
        monthly_trend_dates: Optional[Dict] = None,  # {date_str: bool} 每日是否处于月线趋势中
    ):
        self.initial_capital = capital
        self.capital = capital
        self.contract_multiplier = contract_multiplier
        self.rate = rate
        self.slippage = slippage
        self.price_tick = price_tick
        self.vt_symbol = vt_symbol
        self.margin_rate = margin_rate
        self.max_margin_ratio = max_margin_ratio
        self.monthly_trend_dates = monthly_trend_dates or {}

        self.ma_window = ma_window
        self.ma5_window = ma5_window
        self.breakout_window = breakout_window
        self.atr_window = atr_window
        self.boll_window = boll_window
        self.boll_std = boll_std
        self.risk_per_trade = risk_per_trade
        self.initial_stop_atr = initial_stop_atr
        self.breakeven_trigger_atr = breakeven_trigger_atr
        self.add_position_min_atr = add_position_min_atr
        self.zheng_tu_advantage_atr = zheng_tu_advantage_atr

        # 新增参数
        self.long_one_threshold = long_one_threshold
        self.dc_observe_days = dc_observe_days
        self.dc_revive_days = dc_revive_days
        self.stage3_short_max_attempts = stage3_short_max_attempts
        self.stage3_long_max_attempts = stage3_long_max_attempts
        self.stage3_consolidation_days = stage3_consolidation_days
        self.accel_k_min_gain = accel_k_min_gain
        self.profit_tier_1 = profit_tier_1
        self.profit_tier_2 = profit_tier_2
        self.profit_tier_3 = profit_tier_3

        # 状态
        self.state = "WAITING_D"
        self.direction = "NO_TRADE"
        self.d_close = 0.0
        self.d_low = 0.0
        self.d_high = 0.0
        self.d_atr = 0.0
        self.c_close = 0.0
        self.has_degraded_d = False
        self.degraded_d_close = 0.0

        # DC假死复活
        self.dc_days_since_confirm = 0
        self.dc_in_death_watch = False
        self.dc_death_countdown = 0
        self.dc_death_bar_high = 0.0
        self.dc_death_bar_low = 0.0

        # 持仓
        self.positions = []  # [{entry_price, stop_price, volume, breakeven, entry_atr, entry_date, action}]
        self.last_entry_price = 0.0

        # 阶段追踪
        self.stage1_start = 0.0
        self.stage1_highest = 0.0
        self.stage1_lowest = 999999.0
        self.stage1_gain_pct = 0.0
        self.wave_type = "UNKNOWN"  # "UNKNOWN" / "SHORT_ONE" / "LONG_ONE"
        self.stage2_lowest = 0.0
        self.stage2_highest = 999999.0
        self.stage3_attempt_count = 0
        self.stage3_consolidation_count = 0

        # 加速K线追踪
        self.max_range_in_trend = 0.0
        self.consecutive_new_extremes = 0
        self.is_post_close5_recovery = False

        # 节奏点控制
        self.rhythm_zheng_tu_count = 0
        self.rhythm_total_failures = 0

        # 记录
        self.trades = []
        self.trade_pairs = []
        self.equity_curve = []
        self.daily_pnl = []

    def run(self, df: pd.DataFrame) -> Dict:
        """运行回测"""
        if df.empty or len(df) < self.ma_window + 10:
            return self._empty_result()

        closes = df['close'].values.astype(float)
        highs = df['high'].values.astype(float)
        lows = df['low'].values.astype(float)
        opens = df['open'].values.astype(float)
        dates = df['trade_date'].values

        n = len(closes)
        equity = self.initial_capital
        prev_equity = equity

        # 前日K线数据（用于加速K线检测等）
        prev_bar_high = 0.0
        prev_bar_low = 0.0
        prev2_bar_high = 0.0
        prev2_bar_low = 0.0

        for i in range(self.ma_window + 5, n):
            bar_date = str(dates[i])
            bar_open = opens[i]
            bar_high = highs[i]
            bar_low = lows[i]
            bar_close = closes[i]

            # 计算指标
            ma40 = np.mean(closes[i - self.ma_window:i])
            ma5 = np.mean(closes[i - self.ma5_window:i])
            # 布林带（BLN=10, BLP=1）
            if i >= self.boll_window:
                boll_close = closes[i - self.boll_window:i]
                boll_mid = np.mean(boll_close)
                boll_std_val = np.std(boll_close, ddof=0)
                boll_top = boll_mid + self.boll_std * boll_std_val
                boll_bot = boll_mid - self.boll_std * boll_std_val
            else:
                boll_top = 0.0
                boll_bot = 0.0
            # ATR
            trs = []
            for j in range(i - self.atr_window, i):
                tr = max(
                    highs[j] - lows[j],
                    abs(highs[j] - closes[j - 1]),
                    abs(lows[j] - closes[j - 1])
                )
                trs.append(tr)
            atr = np.mean(trs) if trs else 0

            if atr <= 0:
                self._record_equity(bar_date, equity, bar_close)
                prev2_bar_high = prev_bar_high
                prev2_bar_low = prev_bar_low
                prev_bar_high = bar_high
                prev_bar_low = bar_low
                continue

            # 10日最高最低（不含当日）
            h10 = np.max(highs[i - self.breakout_window:i])
            l10 = np.min(lows[i - self.breakout_window:i])

            # 昨日高低
            yest_high = highs[i - 1]
            yest_low = lows[i - 1]

            # 方向过滤
            if bar_close > ma40:
                new_dir = "LONG"
            elif bar_close < ma40:
                new_dir = "SHORT"
            else:
                new_dir = "NO_TRADE"

            # 方向切换清仓
            if (self.direction != "NO_TRADE" and new_dir != "NO_TRADE"
                    and new_dir != self.direction):
                equity = self._close_all(bar_close, bar_date, equity)
                self._reset_state()

            self.direction = new_dir
            if new_dir == "NO_TRADE":
                self._record_equity(bar_date, equity, bar_close)
                prev2_bar_high = prev_bar_high
                prev2_bar_low = prev_bar_low
                prev_bar_high = bar_high
                prev_bar_low = bar_low
                continue

            # 持仓止损检查
            equity = self._check_stops(bar_high, bar_low, bar_close, bar_date, equity, atr)

            # 保本检查
            self._check_breakeven(bar_close, atr)

            # DC天数追踪
            if self.state in ("STAGE_1", "STAGE_2", "STAGE_3"):
                self.dc_days_since_confirm += 1

            # 状态机
            if self.state == "WAITING_D":
                # 月线趋势过滤：仅在月线出趋势时才寻找D日
                if self._check_monthly_trend_active(bar_date):
                    self._check_d(bar_close, bar_low, bar_high, atr, h10, l10)

            elif self.state == "WAITING_C":
                self._check_c(bar_close, bar_low, bar_high, ma5, atr, bar_date, equity)

            elif self.state == "STAGE_1":
                # DC假死复活检查
                if not self._check_dc_death_and_revive(bar_close, bar_high, bar_low, ma5, bar_date, equity):
                    pass  # DC死亡，已在内部处理
                else:
                    # 更新极值
                    if self.direction == "LONG":
                        self.stage1_highest = max(self.stage1_highest, bar_high)
                    else:
                        self.stage1_lowest = min(self.stage1_lowest, bar_low)

                    # 加速K线检测
                    accel_exit = self._check_acceleration_candle(
                        bar_close, bar_high, bar_low, prev_bar_high, prev_bar_low,
                        bar_date, equity
                    )
                    if accel_exit:
                        equity = accel_exit
                    else:
                        # 检查进入2阶段
                        entered_stage2 = self._check_enter_stage2(
                            bar_close, bar_high, bar_low, boll_top, boll_bot,
                            prev_bar_high, prev_bar_low, prev2_bar_high, prev2_bar_low
                        )

                        if entered_stage2:
                            self._calc_stage1_gain()
                            if self.direction == "LONG":
                                self.stage2_lowest = bar_low
                                self.stage2_highest = self.stage1_highest
                            else:
                                self.stage2_highest = bar_high
                                self.stage2_lowest = self.stage1_lowest
                            self.state = "STAGE_2"
                        else:
                            # 尝试正突加仓
                            equity = self._try_zheng_tu(
                                bar_high, bar_low, bar_open,
                                yest_high, yest_low, atr, bar_date, equity
                            )

            elif self.state == "STAGE_2":
                if self.direction == "LONG":
                    self.stage2_lowest = min(self.stage2_lowest, bar_low)
                    if bar_close < ma40:
                        equity = self._close_all(bar_close, bar_date, equity)
                        self._reset_state()
                    elif bar_high >= boll_top:
                        self.stage3_attempt_count = 0
                        self.stage3_consolidation_count = 0
                        self.rhythm_zheng_tu_count = 0
                        self.state = "STAGE_3"
                else:
                    self.stage2_highest = max(self.stage2_highest, bar_high)
                    if bar_close > ma40:
                        equity = self._close_all(bar_close, bar_date, equity)
                        self._reset_state()
                    elif bar_low <= boll_bot:
                        self.stage3_attempt_count = 0
                        self.stage3_consolidation_count = 0
                        self.rhythm_zheng_tu_count = 0
                        self.state = "STAGE_3"

            elif self.state == "STAGE_3":
                # DC假死复活检查
                if not self._check_dc_death_and_revive(bar_close, bar_high, bar_low, ma5, bar_date, equity):
                    pass
                else:
                    self.stage3_consolidation_count += 1

                    # 按波幅定性决定操作
                    if self.wave_type == "LONG_ONE":
                        # 长一：不做反突，只做正突（最多2次）
                        if self.stage3_attempt_count < self.stage3_long_max_attempts:
                            equity = self._try_zheng_tu(
                                bar_high, bar_low, bar_open,
                                yest_high, yest_low, atr, bar_date, equity,
                                is_stage3=True
                            )
                        else:
                            self.state = "DORMANT"
                    else:
                        # 短一：可做3次，或等10天盘整后正突
                        if self.stage3_attempt_count < self.stage3_short_max_attempts:
                            equity = self._try_zheng_tu(
                                bar_high, bar_low, bar_open,
                                yest_high, yest_low, atr, bar_date, equity,
                                is_stage3=True
                            )
                        elif self.stage3_consolidation_count >= self.stage3_consolidation_days:
                            equity = self._try_zheng_tu(
                                bar_high, bar_low, bar_open,
                                yest_high, yest_low, atr, bar_date, equity,
                                is_stage3=True
                            )

                    # 跌回2阶段（K线触及布林带边界）
                    if self.state == "STAGE_3":  # 未被其他逻辑改变
                        if self.direction == "LONG" and bar_low <= boll_bot:
                            self.state = "STAGE_2"
                        elif self.direction == "SHORT" and bar_high >= boll_top:
                            self.state = "STAGE_2"

                    # 123结构止盈
                    if self.state == "STAGE_3":
                        equity = self._check_123_exit(
                            bar_close, bar_high, bar_low, bar_date, equity,
                            prev_bar_low, prev_bar_high
                        )

            elif self.state == "DORMANT":
                # 休眠状态：等待新D日（月线趋势过滤）
                if self._check_monthly_trend_active(bar_date):
                    self._check_d(bar_close, bar_low, bar_high, atr, h10, l10)

            # 记录权益
            unrealized = self._calc_unrealized_pnl(bar_close)
            cur_equity = equity + unrealized
            daily_change = cur_equity - prev_equity
            self.daily_pnl.append({"date": bar_date, "pnl": round(daily_change, 2)})
            self._record_equity(bar_date, cur_equity, bar_close)
            prev_equity = cur_equity

            # 更新前日K线
            prev2_bar_high = prev_bar_high
            prev2_bar_low = prev_bar_low
            prev_bar_high = bar_high
            prev_bar_low = bar_low

        # 收尾：平掉剩余持仓
        if self.positions:
            final_close = closes[-1]
            final_date = str(dates[-1])
            equity = self._close_all(final_close, final_date, equity)

        return self._build_result(df)

    # ---- D日检测 ----
    def _check_d(self, close, low, high, atr, h10, l10):
        if self.direction == "LONG":
            target = self.degraded_d_close if self.has_degraded_d else h10
            if close >= target:
                self._set_d(close, low, high, atr)
        else:
            target = self.degraded_d_close if self.has_degraded_d else l10
            if close <= target:
                self._set_d(close, low, high, atr)

    def _set_d(self, close, low, high, atr):
        self.d_close = close
        self.d_low = low
        self.d_high = high
        self.d_atr = atr
        self.state = "WAITING_C"
        self.has_degraded_d = False
        self.degraded_d_close = 0.0

    # ---- C日检测 ----
    def _check_c(self, close, low, high, ma5, atr, bar_date, equity):
        # D日失效检查
        if self.direction == "LONG":
            close5 = close < ma5
            break_d_extreme = close <= self.d_low
        else:
            close5 = close > ma5
            break_d_extreme = close >= self.d_high

        if close5 or break_d_extreme:
            # D日失效 → 降级D
            self.degraded_d_close = self.d_close
            self.has_degraded_d = True
            self.state = "WAITING_D"
            # 【关键修复】失效后当天立即检查是否能形成新降级D日
            if self.direction == "LONG":
                new_breakout = close >= self.degraded_d_close
            else:
                new_breakout = close <= self.degraded_d_close
            if new_breakout:
                self._set_d(close, low, high, atr)
            return

        # C日确认
        if self.direction == "LONG":
            is_c = close >= self.d_close
        else:
            is_c = close <= self.d_close

        if is_c:
            self._confirm_dc(close, atr, bar_date, equity)

    def _confirm_dc(self, close, atr, bar_date, equity):
        self.c_close = close
        self.state = "STAGE_1"
        self.stage1_start = close
        self.stage1_highest = close
        self.stage1_lowest = close
        self.dc_days_since_confirm = 0
        self.max_range_in_trend = 0.0
        self.consecutive_new_extremes = 0
        self.is_post_close5_recovery = False
        self.rhythm_zheng_tu_count = 0
        self.rhythm_total_failures = 0

        # 首次进场
        volume = self._calc_volume(atr)
        if volume > 0:
            if self.direction == "LONG":
                stop = close - self.d_atr * self.initial_stop_atr
            else:
                stop = close + self.d_atr * self.initial_stop_atr
            self.positions.append({
                "entry_price": close,
                "stop_price": stop,
                "volume": volume,
                "breakeven": False,
                "entry_atr": self.d_atr,
                "entry_date": bar_date,
                "action": "BUY" if self.direction == "LONG" else "SHORT",
            })
            self.last_entry_price = close
            cost = close * volume * self.contract_multiplier * self.rate + self.slippage * volume
            self.trades.append({
                "date": bar_date, "action": "BUY" if self.direction == "LONG" else "SHORT",
                "price": close, "volume": volume, "cost": round(cost, 2)
            })

    # ---- DC假死复活 ----
    def _check_dc_death_and_revive(self, close, high, low, ma5, bar_date, equity) -> bool:
        """
        DC假死复活机制。返回True=DC存活，False=DC死亡。
        4天内收5 → 2天观察 → 突破收5 K线高点则复活
        """
        if self.dc_in_death_watch:
            self.dc_death_countdown -= 1

            # 恢复判定：收盘价 > 收5 K线高点（严格 >）
            if self.direction == "LONG":
                recovered = close > self.dc_death_bar_high
            else:
                recovered = close < self.dc_death_bar_low

            if recovered:
                self.dc_in_death_watch = False
                self.dc_death_countdown = 0
                self.is_post_close5_recovery = True
                self.rhythm_zheng_tu_count = 0  # 收5恢复后重置节奏点
                return True

            if self.dc_death_countdown <= 0:
                self.dc_in_death_watch = False
                equity_new = self._close_all(close, bar_date, equity)
                self._reset_state()
                return False

            return True

        # 检查收5（4天内）
        if self.dc_days_since_confirm <= self.dc_observe_days:
            if self.direction == "LONG":
                is_close5 = close < ma5
            else:
                is_close5 = close > ma5

            if is_close5:
                self.dc_in_death_watch = True
                self.dc_death_countdown = self.dc_revive_days
                self.dc_death_bar_high = high
                self.dc_death_bar_low = low

        return True

    # ---- 进入2阶段检测 ----
    def _check_enter_stage2(self, close, high, low, boll_top, boll_bot,
                            prev_high, prev_low, prev2_high, prev2_low) -> bool:
        """进入2阶段条件：K线低点碰到BOT（做多）/ K线高点碰到TOP（做空） 或 连续两日高低点下移"""
        if self.direction == "LONG":
            cond_touch_band = low <= boll_bot
        else:
            cond_touch_band = high >= boll_top

        if cond_touch_band:
            return True

        # 连续两日高低点变化
        if prev_high > 0 and prev2_high > 0:
            if self.direction == "LONG":
                day_down_1 = (high < prev_high and low < prev_low)
                day_down_2 = (prev_high < prev2_high and prev_low < prev2_low)
            else:
                day_down_1 = (high > prev_high and low > prev_low)
                day_down_2 = (prev_high > prev2_high and prev_low > prev2_low)
            if day_down_1 and day_down_2:
                return True

        return False

    def _calc_stage1_gain(self):
        if self.stage1_start <= 0:
            self.stage1_gain_pct = 0
            self.wave_type = "SHORT_ONE"
            return
        if self.direction == "LONG":
            self.stage1_gain_pct = (self.stage1_highest - self.stage1_start) / self.stage1_start * 100
        else:
            self.stage1_gain_pct = (self.stage1_start - self.stage1_lowest) / self.stage1_start * 100

        # 波幅定性
        if self.stage1_gain_pct >= self.long_one_threshold:
            self.wave_type = "LONG_ONE"
        else:
            self.wave_type = "SHORT_ONE"

    # ---- 加速K线检测 ----
    def _check_acceleration_candle(self, close, high, low,
                                    prev_high, prev_low,
                                    bar_date, equity):
        """
        加速K线止盈。返回更新后的equity如果触发，否则返回None。
        条件：波幅>=10% + 连续创新极值 + 振幅最大 + 非收5后起跳K
        """
        if not self.positions:
            return None

        bar_range = high - low

        # 条件1：波幅
        if self.stage1_start > 0:
            if self.direction == "LONG":
                gain_pct = (close - self.stage1_start) / self.stage1_start * 100
            else:
                gain_pct = (self.stage1_start - close) / self.stage1_start * 100
        else:
            gain_pct = 0

        # 条件2：连续创新极值
        if prev_high > 0:
            if self.direction == "LONG":
                new_extreme = high > prev_high
            else:
                new_extreme = low < prev_low
            if new_extreme:
                self.consecutive_new_extremes += 1
            else:
                self.consecutive_new_extremes = 0
        else:
            self.consecutive_new_extremes = 0

        # 条件3：排除收5后起跳K线
        is_post_close5 = self.is_post_close5_recovery
        if is_post_close5:
            self.is_post_close5_recovery = False
            self.max_range_in_trend = max(self.max_range_in_trend, bar_range)
            return None

        # 条件4：振幅最大
        is_largest_range = bar_range > self.max_range_in_trend if self.max_range_in_trend > 0 else False

        # 更新趋势最大振幅
        self.max_range_in_trend = max(self.max_range_in_trend, bar_range)

        # 综合判定
        is_accel = (
            gain_pct >= self.accel_k_min_gain
            and self.consecutive_new_extremes >= 2
            and is_largest_range
            and not is_post_close5
        )

        if is_accel:
            equity = self._close_all(close, bar_date, equity)
            self._reset_state()
            return equity

        return None

    # ---- 正突进场 ----
    def _try_zheng_tu(self, high, low, open_p, yest_high, yest_low, atr,
                       bar_date, equity, is_stage3=False):
        if not self.positions:
            return equity
        # 节奏点控制
        if self.rhythm_zheng_tu_count >= 2:
            return equity
        if self.direction == "LONG":
            if high >= yest_high:
                trigger = max(open_p, yest_high) if open_p > yest_high else yest_high
                return self._exec_zheng_tu(trigger, atr, bar_date, equity, is_stage3)
        else:
            if low <= yest_low:
                trigger = min(open_p, yest_low) if open_p < yest_low else yest_low
                return self._exec_zheng_tu(trigger, atr, bar_date, equity, is_stage3)
        return equity

    def _exec_zheng_tu(self, trigger, atr, bar_date, equity, is_stage3=False):
        if self.last_entry_price <= 0:
            return equity

        # 间距检查
        if self.direction == "LONG":
            dist = trigger - self.last_entry_price
        else:
            dist = self.last_entry_price - trigger

        if dist < atr * self.add_position_min_atr:
            return equity

        # 0.2ATR优势检查
        if self.direction == "LONG":
            adv = trigger - self.last_entry_price
        else:
            adv = self.last_entry_price - trigger

        if adv < atr * self.zheng_tu_advantage_atr:
            return equity

        # 失败减仓
        volume = self._calc_volume_with_reduction(atr)
        if volume <= 0:
            return equity

        # 保证金检查
        if not self._can_open_position(equity, trigger, volume):
            return equity

        if self.direction == "LONG":
            stop = trigger - atr * self.initial_stop_atr
        else:
            stop = trigger + atr * self.initial_stop_atr

        self.positions.append({
            "entry_price": trigger, "stop_price": stop, "volume": volume,
            "breakeven": False, "entry_atr": atr,
            "entry_date": bar_date,
            "action": "ADD_LONG" if self.direction == "LONG" else "ADD_SHORT",
        })
        self.last_entry_price = trigger
        cost = trigger * volume * self.contract_multiplier * self.rate + self.slippage * volume
        self.trades.append({
            "date": bar_date, "action": "ADD_LONG" if self.direction == "LONG" else "ADD_SHORT",
            "price": trigger, "volume": volume, "cost": round(cost, 2)
        })

        self.rhythm_zheng_tu_count += 1
        if is_stage3:
            self.stage3_attempt_count += 1

        return equity

    # ---- 止损 ----
    def _check_stops(self, high, low, close, bar_date, equity, atr):
        to_remove = []
        for idx, pos in enumerate(self.positions):
            if self.direction == "LONG":
                if low <= pos["stop_price"]:
                    exit_p = pos["stop_price"]
                    pnl = (exit_p - pos["entry_price"]) * pos["volume"] * self.contract_multiplier
                    cost = exit_p * pos["volume"] * self.contract_multiplier * self.rate + self.slippage * pos["volume"]
                    equity += pnl - cost
                    self.trades.append({
                        "date": bar_date, "action": "STOP_LOSS",
                        "price": exit_p, "volume": pos["volume"],
                        "pnl": round(pnl - cost, 2)
                    })
                    self._record_trade_pair(pos, exit_p, bar_date, "STOP_LOSS", pnl - cost)
                    to_remove.append(idx)
                    self.rhythm_total_failures += 1
            else:
                if high >= pos["stop_price"]:
                    exit_p = pos["stop_price"]
                    pnl = (pos["entry_price"] - exit_p) * pos["volume"] * self.contract_multiplier
                    cost = exit_p * pos["volume"] * self.contract_multiplier * self.rate + self.slippage * pos["volume"]
                    equity += pnl - cost
                    self.trades.append({
                        "date": bar_date, "action": "STOP_LOSS",
                        "price": exit_p, "volume": pos["volume"],
                        "pnl": round(pnl - cost, 2)
                    })
                    self._record_trade_pair(pos, exit_p, bar_date, "STOP_LOSS", pnl - cost)
                    to_remove.append(idx)
                    self.rhythm_total_failures += 1
        for idx in reversed(to_remove):
            self.positions.pop(idx)
        # 全部持仓被止损清空后，重置状态机回到WAITING_D
        if to_remove and not self.positions:
            self._reset_state()
        return equity

    def _check_breakeven(self, close, atr):
        for pos in self.positions:
            if pos["breakeven"] or pos.get("entry_atr", 0) <= 0:
                continue
            if self.direction == "LONG":
                profit = close - pos["entry_price"]
            else:
                profit = pos["entry_price"] - close
            if profit >= pos["entry_atr"] * self.breakeven_trigger_atr:
                pos["stop_price"] = pos["entry_price"]
                pos["breakeven"] = True

    def _record_trade_pair(self, pos, exit_price, exit_date, exit_type, net_pnl):
        """记录一笔完整的开平仓配对"""
        entry_price = pos["entry_price"]
        volume = pos["volume"]
        entry_date = pos.get("entry_date", "")
        action = pos.get("action", "BUY")
        direction = "LONG" if action in ("BUY", "ADD_LONG") else "SHORT"
        if direction == "LONG":
            profit_pct = (exit_price - entry_price) / entry_price * 100 if entry_price > 0 else 0
        else:
            profit_pct = (entry_price - exit_price) / entry_price * 100 if entry_price > 0 else 0
        holding_days = 0
        try:
            from datetime import datetime as dt
            fmt = "%Y%m%d"
            d1 = dt.strptime(str(entry_date)[:8], fmt)
            d2 = dt.strptime(str(exit_date)[:8], fmt)
            holding_days = (d2 - d1).days
        except Exception:
            pass
        self.trade_pairs.append({
            "entry_date": str(entry_date),
            "exit_date": str(exit_date),
            "direction": direction,
            "entry_action": action,
            "entry_price": round(entry_price, 2),
            "exit_price": round(exit_price, 2),
            "volume": volume,
            "profit": round(net_pnl, 2),
            "profit_pct": round(profit_pct, 2),
            "exit_type": exit_type,
            "holding_days": holding_days,
        })

    # ---- 123结构止盈（4档） ----
    def _check_123_exit(self, close, high, low, bar_date, equity,
                         prev_low=0, prev_high=0):
        if not self.positions:
            return equity
        gain = self.stage1_gain_pct

        if gain < self.profit_tier_1:
            # 档1（<10%）：跌破2阶段低点/高点
            if self.direction == "LONG" and close < self.stage2_lowest:
                equity = self._close_all(close, bar_date, equity)
                self._reset_state()
            elif self.direction == "SHORT" and close > self.stage2_highest:
                equity = self._close_all(close, bar_date, equity)
                self._reset_state()

        elif gain < self.profit_tier_2:
            # 档2（10-20%）：跌破前日低点/高点
            if prev_low > 0 and self.direction == "LONG" and close < prev_low:
                equity = self._close_all(close, bar_date, equity)
                self._reset_state()
            elif prev_high > 0 and self.direction == "SHORT" and close > prev_high:
                equity = self._close_all(close, bar_date, equity)
                self._reset_state()

        elif gain < self.profit_tier_3:
            # 档3（20-30%）：尝试次数用完直接平仓
            max_attempts = (self.stage3_long_max_attempts
                           if self.wave_type == "LONG_ONE"
                           else self.stage3_short_max_attempts)
            if self.stage3_attempt_count >= max_attempts:
                equity = self._close_all(close, bar_date, equity)
                self._reset_state()

        else:
            # 档4（>=30%）：考虑出场
            equity = self._close_all(close, bar_date, equity)
            self._reset_state()

        return equity

    # ---- 辅助 ----
    def _calc_total_margin(self, current_price: float) -> float:
        """计算当前全部持仓的保证金占用"""
        total_margin = 0.0
        for pos in self.positions:
            price = current_price  # 用当前价格计算保证金
            total_margin += price * pos["volume"] * self.contract_multiplier * self.margin_rate
        return total_margin

    def _calc_margin_ratio(self, equity: float, current_price: float) -> float:
        """计算保证金占用比例 = 保证金 / 权益"""
        if equity <= 0:
            return 1.0
        total_margin = self._calc_total_margin(current_price)
        return total_margin / equity

    def _can_open_position(self, equity: float, current_price: float,
                           volume: int) -> bool:
        """检查新开仓后保证金是否超限"""
        if volume <= 0:
            return False
        current_margin = self._calc_total_margin(current_price)
        new_margin = current_price * volume * self.contract_multiplier * self.margin_rate
        total_margin = current_margin + new_margin
        unrealized = self._calc_unrealized_pnl(current_price)
        total_equity = equity + unrealized
        if total_equity <= 0:
            return False
        return (total_margin / total_equity) < self.max_margin_ratio

    def _check_monthly_trend_active(self, bar_date: str) -> bool:
        """检查当前日期是否处于月线趋势激活状态"""
        if not self.monthly_trend_dates:
            return True  # 未设置月线过滤则默认全部放行
        return self.monthly_trend_dates.get(str(bar_date)[:8], False)

    def _calc_volume(self, atr):
        """标准仓位计算"""
        if atr <= 0:
            return 0
        # 股指特判
        symbol = self.vt_symbol.upper()
        if any(idx in symbol for idx in ["IF", "IC", "IM", "IH"]):
            return 1
        stop_dist = atr * self.initial_stop_atr
        if stop_dist <= 0:
            return 0
        risk = self.initial_capital * self.risk_per_trade
        per_lot = stop_dist * self.contract_multiplier
        if per_lot <= 0:
            return 0
        vol = int(risk / per_lot)
        return vol if vol >= 1 else 0

    def _calc_volume_with_reduction(self, atr):
        """带失败减仓的仓位计算"""
        base_volume = self._calc_volume(atr)
        if self.rhythm_total_failures == 0:
            return base_volume
        elif self.rhythm_total_failures == 1:
            return max(1, int(base_volume * 0.7)) if base_volume > 0 else 0
        else:
            return max(1, int(base_volume * 0.5)) if base_volume > 0 else 0

    def _close_all(self, price, bar_date, equity):
        total_pnl = 0
        total_cost = 0
        total_vol = 0
        for pos in self.positions:
            if self.direction == "LONG":
                pnl = (price - pos["entry_price"]) * pos["volume"] * self.contract_multiplier
            else:
                pnl = (pos["entry_price"] - price) * pos["volume"] * self.contract_multiplier
            cost = price * pos["volume"] * self.contract_multiplier * self.rate + self.slippage * pos["volume"]
            total_pnl += pnl
            total_cost += cost
            total_vol += pos["volume"]
            self._record_trade_pair(pos, price, bar_date, "CLOSE_ALL", pnl - cost)
        if total_vol > 0:
            equity += total_pnl - total_cost
            self.trades.append({
                "date": bar_date, "action": "CLOSE_ALL",
                "price": price, "volume": total_vol,
                "pnl": round(total_pnl - total_cost, 2)
            })
        self.positions.clear()
        self.last_entry_price = 0.0
        return equity

    def _calc_unrealized_pnl(self, close):
        pnl = 0
        for pos in self.positions:
            if self.direction == "LONG":
                pnl += (close - pos["entry_price"]) * pos["volume"] * self.contract_multiplier
            else:
                pnl += (pos["entry_price"] - close) * pos["volume"] * self.contract_multiplier
        return pnl

    def _reset_state(self):
        self.state = "WAITING_D"
        self.d_close = 0.0
        self.d_low = 0.0
        self.d_high = 0.0
        self.d_atr = 0.0
        self.c_close = 0.0
        self.has_degraded_d = False
        self.degraded_d_close = 0.0
        self.dc_days_since_confirm = 0
        self.dc_in_death_watch = False
        self.dc_death_countdown = 0
        self.dc_death_bar_high = 0.0
        self.dc_death_bar_low = 0.0
        self.stage1_start = 0.0
        self.stage1_highest = 0.0
        self.stage1_lowest = 999999.0
        self.stage1_gain_pct = 0.0
        self.wave_type = "UNKNOWN"
        self.stage2_lowest = 0.0
        self.stage2_highest = 999999.0
        self.stage3_attempt_count = 0
        self.stage3_consolidation_count = 0
        self.max_range_in_trend = 0.0
        self.consecutive_new_extremes = 0
        self.is_post_close5_recovery = False
        self.rhythm_zheng_tu_count = 0
        self.rhythm_total_failures = 0

    def _record_equity(self, bar_date, equity, close):
        self.equity_curve.append({
            "date": bar_date,
            "equity": round(equity + self._calc_unrealized_pnl(close), 2),
            "close": round(close, 2),
        })

    def _empty_result(self):
        return {
            "total_return": 0, "total_return_pct": 0,
            "total_trades": 0, "win_trades": 0, "loss_trades": 0,
            "win_rate": 0, "profit_loss_ratio": 0, "max_drawdown": 0, "sharpe_ratio": 0,
            "final_capital": self.initial_capital,
            "equity_curve": [], "price_curve": [], "trade_records": [],
            "trade_pairs": [],
        }

    def _build_result(self, df):
        equities = [e["equity"] for e in self.equity_curve]
        if not equities:
            return self._empty_result()

        final = equities[-1]
        total_ret = final - self.initial_capital
        total_ret_pct = total_ret / self.initial_capital * 100

        # 最大回撤
        peak = self.initial_capital
        max_dd = 0
        for eq in equities:
            if eq > peak:
                peak = eq
            dd = (peak - eq) / peak * 100
            if dd > max_dd:
                max_dd = dd

        # 盈亏交易统计
        close_trades = [t for t in self.trades if t["action"] in ("STOP_LOSS", "CLOSE_ALL") and "pnl" in t]
        win = sum(1 for t in close_trades if t["pnl"] > 0)
        loss = sum(1 for t in close_trades if t["pnl"] <= 0)
        total_t = len(close_trades)
        win_rate = win / total_t if total_t > 0 else 0

        # 盈亏比 = 平均盈利 / 平均亏损(绝对值)
        win_pnls = [t["pnl"] for t in close_trades if t["pnl"] > 0]
        loss_pnls = [abs(t["pnl"]) for t in close_trades if t["pnl"] <= 0]
        avg_win = np.mean(win_pnls) if win_pnls else 0
        avg_loss = np.mean(loss_pnls) if loss_pnls else 0
        profit_loss_ratio = round(avg_win / avg_loss, 2) if avg_loss > 0 else 0

        # Sharpe (简化：日收益率)
        daily_rets = []
        for i in range(1, len(equities)):
            if equities[i - 1] > 0:
                daily_rets.append((equities[i] - equities[i - 1]) / equities[i - 1])
        if daily_rets:
            sharpe = (np.mean(daily_rets) / np.std(daily_rets) * np.sqrt(252)
                      if np.std(daily_rets) > 0 else 0)
        else:
            sharpe = 0

        return {
            "final_capital": round(final, 2),
            "total_return": round(total_ret, 2),
            "total_return_pct": round(total_ret_pct, 2),
            "total_trades": total_t,
            "win_trades": win,
            "loss_trades": loss,
            "win_rate": round(win_rate, 4),
            "profit_loss_ratio": profit_loss_ratio,
            "max_drawdown": round(-max_dd, 2),
            "sharpe_ratio": round(sharpe, 4),
            "equity_curve": self.equity_curve,
            "price_curve": [{"date": e["date"], "price": e["close"]} for e in self.equity_curve if "close" in e],
            "trade_records": self.trades,
            "trade_pairs": self.trade_pairs,
        }


# ==================== 写入 Dashboard 数据库 ====================

def _ensure_backtest_table(cursor):
    """确保回测结果表存在"""
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS backtest_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            strategy_name TEXT NOT NULL,
            vt_symbol TEXT NOT NULL,
            start_date TEXT,
            end_date TEXT,
            strategy_params TEXT,
            initial_capital REAL DEFAULT 1000000,
            final_capital REAL,
            total_return REAL,
            total_return_pct REAL,
            total_trades INTEGER DEFAULT 0,
            win_trades INTEGER DEFAULT 0,
            loss_trades INTEGER DEFAULT 0,
            win_rate REAL DEFAULT 0,
            profit_loss_ratio REAL DEFAULT 0,
            max_drawdown REAL DEFAULT 0,
            sharpe_ratio REAL DEFAULT 0,
            buy_hold_return REAL DEFAULT 0,
            excess_return REAL DEFAULT 0,
            equity_curve TEXT,
            price_curve TEXT,
            trade_records TEXT,
            trade_pairs TEXT,
            status TEXT DEFAULT 'completed',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    try:
        cursor.execute("ALTER TABLE backtest_results ADD COLUMN trade_pairs TEXT")
    except Exception:
        pass
    try:
        cursor.execute("ALTER TABLE backtest_results ADD COLUMN profit_loss_ratio REAL DEFAULT 0")
    except Exception:
        pass


def save_to_dashboard_db(symbol: str, config: dict, result: dict, df: pd.DataFrame, strategy_suffix: str = ""):
    """将回测结果写入 dashboard 的 SQLite 数据库"""
    import sqlite3

    db_path = PROJECT_ROOT / "data" / "patrick_quant.db"

    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()

    _ensure_backtest_table(cursor)

    dates = df['trade_date'].values
    start_date = str(dates[0])
    end_date = str(dates[-1])

    # 买入持有收益
    first_close = float(df['close'].iloc[0])
    last_close = float(df['close'].iloc[-1])
    buy_hold_ret = (last_close - first_close) / first_close * 100
    excess = result["total_return_pct"] - buy_hold_ret

    vt_symbol = f"{symbol}.{config['exchange']}"

    params = json.dumps({
        "ma_window": 40, "breakout_window": 10, "atr_window": 14,
        "initial_stop_atr": 0.7, "breakeven_trigger_atr": 1.5,
        "long_one_threshold": 15.0, "dc_observe_days": 4,
        "dc_revive_days": 2, "accel_k_min_gain": 10.0,
        "profit_tiers": [10, 20, 30],
        "contract_multiplier": config["contract_multiplier"],
    })

    cursor.execute("""
        INSERT INTO backtest_results (
            strategy_name, vt_symbol, start_date, end_date,
            strategy_params, initial_capital, final_capital,
            total_return, total_return_pct,
            total_trades, win_trades, loss_trades, win_rate,
            profit_loss_ratio,
            max_drawdown, sharpe_ratio, buy_hold_return, excess_return,
            equity_curve, price_curve, trade_records, trade_pairs, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        "DCEzMoneySniper" + strategy_suffix,
        vt_symbol,
        start_date,
        end_date,
        params,
        INITIAL_CAPITAL,
        result["final_capital"],
        result["total_return"],
        result["total_return_pct"],
        result["total_trades"],
        result["win_trades"],
        result["loss_trades"],
        result["win_rate"],
        result.get("profit_loss_ratio", 0),
        result["max_drawdown"],
        result["sharpe_ratio"],
        round(buy_hold_ret, 2),
        round(excess, 2),
        json.dumps(result["equity_curve"]),
        json.dumps(result["price_curve"]),
        json.dumps(result["trade_records"]),
        json.dumps(result.get("trade_pairs", [])),
        "completed",
    ))

    conn.commit()
    row_id = cursor.lastrowid
    conn.close()

    # 通知 dashboard 刷新（非阻塞，失败不影响主流程）
    notify_dashboard("backtest_completed", {
        "id": row_id,
        "symbol": vt_symbol,
        "strategy": "DCEzMoneySniper",
        "return_pct": result["total_return_pct"],
    })

    return row_id


def save_aggregated_to_dashboard_db(
    all_results: List[Dict],
    start_date: str,
    end_date: str,
    strategy_suffix: str = "",
    trend_symbols: Optional[Dict] = None,
):
    """
    将全品种聚合回测结果以 vt_symbol='ALL' 写入 dashboard 数据库。
    all_results: [{symbol, name, result, ...}, ...]
    """
    import sqlite3

    if not all_results:
        return None

    db_path = PROJECT_ROOT / "data" / "patrick_quant.db"
    conn = sqlite3.connect(str(db_path))
    cursor = conn.cursor()
    _ensure_backtest_table(cursor)

    # 聚合统计
    total_return = sum(r["result"]["total_return"] for r in all_results)
    total_trades = sum(r["result"]["total_trades"] for r in all_results)
    total_wins = sum(r["result"]["win_trades"] for r in all_results)
    total_losses = sum(r["result"]["loss_trades"] for r in all_results)
    win_rate = total_wins / total_trades if total_trades > 0 else 0

    # 聚合盈亏比：加权平均
    all_pl_ratios = [r["result"].get("profit_loss_ratio", 0) for r in all_results]
    avg_pl_ratio = np.mean([p for p in all_pl_ratios if p > 0]) if any(p > 0 for p in all_pl_ratios) else 0

    # 最大回撤：取所有品种中最差的
    max_dd = min(r["result"]["max_drawdown"] for r in all_results)

    # Sharpe：简单平均
    avg_sharpe = np.mean([r["result"]["sharpe_ratio"] for r in all_results])

    total_return_pct = total_return / INITIAL_CAPITAL * 100

    # 品种列表信息
    symbols_info = []
    for r in all_results:
        symbols_info.append({
            "symbol": r["symbol"],
            "name": r["name"],
            "return_pct": r["result"]["total_return_pct"],
            "trades": r["result"]["total_trades"],
        })

    params = json.dumps({
        "mode": "auto_filtered",
        "symbols_count": len(all_results),
        "symbols": symbols_info,
        "trend_symbols": list(trend_symbols.keys()) if trend_symbols else [],
    })

    # 聚合所有 trade_pairs
    all_trade_pairs = []
    all_trade_records = []
    for r in all_results:
        for tp in r["result"].get("trade_pairs", []):
            tp_copy = dict(tp)
            tp_copy["symbol"] = r["symbol"]
            tp_copy["symbol_name"] = r["name"]
            all_trade_pairs.append(tp_copy)
        for tr in r["result"].get("trade_records", []):
            tr_copy = dict(tr)
            tr_copy["symbol"] = r["symbol"]
            tr_copy["symbol_name"] = r["name"]
            all_trade_records.append(tr_copy)

    cursor.execute("""
        INSERT INTO backtest_results (
            strategy_name, vt_symbol, start_date, end_date,
            strategy_params, initial_capital, final_capital,
            total_return, total_return_pct,
            total_trades, win_trades, loss_trades, win_rate,
            profit_loss_ratio,
            max_drawdown, sharpe_ratio, buy_hold_return, excess_return,
            equity_curve, price_curve, trade_records, trade_pairs, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        "DCEzMoneySniper" + strategy_suffix,
        "ALL",
        start_date,
        end_date,
        params,
        INITIAL_CAPITAL,
        round(INITIAL_CAPITAL + total_return, 2),
        round(total_return, 2),
        round(total_return_pct, 2),
        total_trades,
        total_wins,
        total_losses,
        round(win_rate, 4),
        round(avg_pl_ratio, 2),
        round(max_dd, 2),
        round(avg_sharpe, 4),
        0,  # buy_hold_return N/A for ALL
        0,  # excess_return N/A for ALL
        json.dumps([]),  # equity_curve 聚合意义不大，留空
        json.dumps([]),  # price_curve N/A for ALL
        json.dumps(all_trade_records),
        json.dumps(all_trade_pairs),
        "completed",
    ))

    conn.commit()
    row_id = cursor.lastrowid
    conn.close()

    notify_dashboard("backtest_completed", {
        "id": row_id,
        "symbol": "ALL",
        "strategy": "DCEzMoneySniper",
        "return_pct": round(total_return_pct, 2),
    })

    return row_id


def notify_dashboard(event: str, data: dict, base_url: str = "http://localhost:8000"):
    """通知 dashboard 后端有新回测结果（通过 HTTP POST）"""
    import urllib.request
    import urllib.error
    try:
        payload = json.dumps({"event": event, "data": data}).encode("utf-8")
        req = urllib.request.Request(
            f"{base_url}/api/v1/backtest/notify",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=3) as resp:
            pass  # 静默成功
    except (urllib.error.URLError, OSError, Exception):
        pass  # dashboard 不在线也不影响回测


# ==================== 主流程 ====================

INITIAL_CAPITAL = 2000000.0  # 初始资金200万
MAX_MARGIN_RATIO = 0.80     # 最大保证金占用比例80%


def build_monthly_trend_dates(df_daily: pd.DataFrame,
                              ma_window: int = 40, breakout_window: int = 10,
                              ts_code: str = "", use_cache: bool = True) -> dict:
    """
    基于日线数据生成每日月线趋势状态映射。
    逐月滚动检查月线是否满足D日+MA40条件，
    当月满足条件时，该月内所有日期标记为True。

    优化：对历史已结束月份使用 market_data.db 缓存，
    仅对当前未完结月份重新计算。

    返回: {date_str: True/False}
    """
    if df_daily.empty:
        return {}

    df = df_daily.copy()
    df['trade_date_dt'] = pd.to_datetime(df['trade_date'].astype(str))
    df['year_month'] = df['trade_date_dt'].dt.to_period('M')

    monthly = resample_daily_to_monthly(df)
    if len(monthly) < 3:
        return {}

    # ---- 缓存层：尝试从数据库读取已缓存的月线趋势 ----
    cached_trends = {}
    db = None
    all_year_months = []
    for idx in range(2, len(monthly)):
        ym = monthly.iloc[idx]['year_month']
        all_year_months.append(str(ym))

    if use_cache and ts_code:
        try:
            from market_data.db.database import MarketDatabase
            db = MarketDatabase()
            cached_trends = db.get_monthly_trend_cache(ts_code, all_year_months)
        except Exception:
            cached_trends = {}

    # 判断当前月（未完结，不可缓存）
    from datetime import datetime as _dt
    current_ym = _dt.now().strftime("%Y-%m")

    # ---- 计算月线趋势 ----
    month_trend = {}
    new_cache_records = []

    for idx in range(2, len(monthly)):
        ym = monthly.iloc[idx]['year_month']
        ym_str = str(ym)

        # 历史月份命中缓存直接使用
        if ym_str in cached_trends and ym_str != current_ym:
            month_trend[ym] = cached_trends[ym_str]['has_trend']
            continue

        # 计算趋势
        sub_monthly = monthly.iloc[:idx + 1]
        closes = sub_monthly['close'].values.astype(float)
        highs = sub_monthly['high'].values.astype(float)
        lows = sub_monthly['low'].values.astype(float)

        actual_ma = min(ma_window, len(closes) - 1)
        if actual_ma < 5:
            month_trend[ym] = False
            if ym_str != current_ym:
                new_cache_records.append({
                    'ts_code': ts_code, 'year_month': ym_str,
                    'has_trend': 0, 'direction': 'NONE'
                })
            continue

        ma40_val = np.mean(closes[-actual_ma - 1:-1])
        last_close = closes[-1]

        actual_bo = min(breakout_window, len(highs) - 1)
        if actual_bo < 2:
            month_trend[ym] = False
            if ym_str != current_ym:
                new_cache_records.append({
                    'ts_code': ts_code, 'year_month': ym_str,
                    'has_trend': 0, 'direction': 'NONE'
                })
            continue

        # 做多趋势
        h_n = np.max(highs[-actual_bo - 1:-1])
        long_trend = (last_close >= h_n) and (last_close > ma40_val)

        # 做空趋势
        l_n = np.min(lows[-actual_bo - 1:-1])
        short_trend = (last_close <= l_n) and (last_close < ma40_val)

        has_trend = long_trend or short_trend
        month_trend[ym] = has_trend

        direction = 'NONE'
        if long_trend:
            direction = 'LONG'
        elif short_trend:
            direction = 'SHORT'

        # 只缓存历史已完结月份
        if ym_str != current_ym:
            new_cache_records.append({
                'ts_code': ts_code, 'year_month': ym_str,
                'has_trend': 1 if has_trend else 0, 'direction': direction
            })

    # ---- 回写缓存 ----
    if new_cache_records and db:
        try:
            db.save_monthly_trend_cache(new_cache_records)
        except Exception:
            pass  # 缓存写入失败不影响主流程

    # 映射到每日
    trend_dates = {}
    for _, row in df.iterrows():
        ym = row['year_month']
        date_str = str(row['trade_date'])[:8]
        trend_dates[date_str] = month_trend.get(ym, False)

    return trend_dates


def run_yearly_backtest(year: int, md: MarketData, skip_existing: bool = False):
    """对指定年度运行全品种回测（含月线趋势自动筛选 + 保证金控制）
    自动筛选：仅回测月线出趋势的品种，并将聚合结果以 vt_symbol='ALL' 写入数据库
    """
    # 回测区间：取更早数据用于月线指标预热
    data_start = f"{year - 4}0101"  # 往前取4年，保证月线MA40有足够数据
    bt_start = f"{year}0101"
    bt_end = f"{year}1231"

    # 查询已完成品种
    existing_symbols = set()
    has_all_result = False
    if skip_existing:
        try:
            import sqlite3
            db_path = str(PROJECT_ROOT / "data" / "patrick_quant.db")
            conn = sqlite3.connect(db_path)
            rows = conn.execute(
                "SELECT vt_symbol FROM backtest_results WHERE strategy_name=?",
                (f"DCEzMoneySniper_{year}",)
            ).fetchall()
            existing_symbols = set(r[0] for r in rows)
            has_all_result = "ALL" in existing_symbols
            conn.close()
        except Exception:
            pass

    if has_all_result and skip_existing:
        print(f"\n  ⏭ 跳过 {year}年 - 已有 ALL 聚合回测结果")
        return []

    print(f"\n{'=' * 60}")
    print(f"DC EZ Money Sniper 策略回测 - {year}年（自动筛选模式）")
    print(f"初始资金: {INITIAL_CAPITAL:,.0f}元")
    print(f"保证金上限: {MAX_MARGIN_RATIO*100:.0f}%")
    print(f"品种: {len(SYMBOL_CONFIG)}个期货品种 → 月线趋势自动筛选")
    if existing_symbols:
        print(f"已完成: {len(existing_symbols)}个 (将跳过)")
    print(f"回测区间: {bt_start} ~ {bt_end}")
    print(f"{'=' * 60}")

    results_summary = []
    aggregated_results = []  # 用于聚合保存
    skipped_no_trend = []

    for symbol, config in SYMBOL_CONFIG.items():
        ts_code = config["ts_code_fmt"]

        # 跳过已完成品种（单品种结果）
        if ts_code in existing_symbols and skip_existing:
            print(f"\n  ⏭ 跳过 {config['name']}({symbol}) - 已有回测结果")
            continue

        print(f"\n{'─' * 50}")
        print(f"[{year}] 回测 {config['name']}({symbol}) - {ts_code}")
        print(f"{'─' * 50}")

        # 获取数据（多取几年用于月线指标预热）
        try:
            df = md.get_daily(ts_code, start=data_start, end=bt_end)
        except Exception as e:
            print(f"  ❌ 获取数据失败: {e}")
            continue

        if df.empty:
            print(f"  ❌ 无数据")
            continue

        print(f"  获取到 {len(df)} 条日K数据 [{df['trade_date'].iloc[0]} ~ {df['trade_date'].iloc[-1]}]")

        # 生成月线趋势日期映射（带缓存）
        monthly_trend = build_monthly_trend_dates(df, ts_code=ts_code)
        # 统计回测区间内有多少天处于月线趋势中
        bt_trend_days = sum(1 for d, v in monthly_trend.items()
                           if v and d >= bt_start and d <= bt_end)
        bt_total_days = sum(1 for d in monthly_trend.keys()
                           if d >= bt_start and d <= bt_end)
        print(f"  月线趋势: {bt_trend_days}/{bt_total_days}天活跃")

        if bt_trend_days == 0:
            print(f"  ⏭ 跳过 - {year}年内无月线趋势信号")
            skipped_no_trend.append(config['name'])
            continue

        # 运行回测
        engine = DCBacktestEngine(
            capital=INITIAL_CAPITAL,
            contract_multiplier=config["contract_multiplier"],
            rate=config["rate"],
            slippage=config["slippage"],
            price_tick=config["price_tick"],
            vt_symbol=ts_code,
            margin_rate=config.get("margin_rate", 0.10),
            max_margin_ratio=MAX_MARGIN_RATIO,
            monthly_trend_dates=monthly_trend,
        )

        result = engine.run(df)

        print(f"  最终资金: {result['final_capital']:,.2f}")
        print(f"  总收益率: {result['total_return_pct']:.2f}%")
        print(f"  总交易数: {result['total_trades']}")
        print(f"  胜率: {result['win_rate'] * 100:.1f}%")
        print(f"  最大回撤: {result['max_drawdown']:.2f}%")
        print(f"  Sharpe: {result['sharpe_ratio']:.4f}")

        results_summary.append({
            "symbol": symbol,
            "name": config["name"],
            "return_pct": result["total_return_pct"],
            "trades": result["total_trades"],
            "win_rate": result["win_rate"],
            "max_dd": result["max_drawdown"],
        })

        aggregated_results.append({
            "symbol": symbol,
            "name": config["name"],
            "config": config,
            "result": result,
            "df": df,
        })

    # 汇总
    print(f"\n{'=' * 60}")
    print(f"{year}年 回测汇总")
    print(f"{'=' * 60}")
    print(f"{'品种':<8} {'收益率':>10} {'交易数':>8} {'胜率':>8} {'最大回撤':>10}")
    print("-" * 50)
    for r in sorted(results_summary, key=lambda x: x['return_pct'], reverse=True):
        print(f"{r['name']:<8} {r['return_pct']:>9.2f}% {r['trades']:>8} "
              f"{r['win_rate']*100:>7.1f}% {r['max_dd']:>9.2f}%")

    if skipped_no_trend:
        print(f"\n月线无趋势跳过({len(skipped_no_trend)}个): {', '.join(skipped_no_trend)}")

    # 保存聚合结果（vt_symbol='ALL'）
    if aggregated_results:
        try:
            agg_row_id = save_aggregated_to_dashboard_db(
                aggregated_results,
                start_date=bt_start,
                end_date=bt_end,
                strategy_suffix=f"_{year}",
            )
            print(f"\n  ✅ 聚合结果已写入 dashboard 数据库 (id={agg_row_id}, vt_symbol=ALL)")
            print(f"     包含 {len(aggregated_results)} 个品种的回测数据")
        except Exception as e:
            print(f"\n  ❌ 聚合结果写入数据库失败: {e}")
            import traceback
            traceback.print_exc()

    print(f"\n✅ {year}年 共 {len(results_summary)} 个品种回测完成"
          f"（{len(skipped_no_trend)} 个月线无趋势跳过）")
    return results_summary


def main():
    import sys as _sys

    # 支持命令行指定年份，默认回测最近一年
    # 支持 --skip-existing 跳过已有结果的品种
    years = []
    skip_existing = "--skip-existing" in _sys.argv
    for arg in _sys.argv[1:]:
        if arg.startswith("-"):
            continue
        try:
            years.append(int(arg))
        except ValueError:
            pass

    if not years:
        # 默认：最近一年
        years = None  # 标记使用旧逻辑

    # 初始化行情源
    MarketData._instance = None
    md = MarketData(source="tinyshare")
    print("✅ 使用 tinyshare 真实数据源")

    if years:
        all_results = {}
        for y in years:
            all_results[y] = run_yearly_backtest(y, md, skip_existing=skip_existing)

        # 如果回测了多年，打印对比汇总
        if len(years) > 1:
            print(f"\n{'=' * 70}")
            print("多年度对比汇总")
            print(f"{'=' * 70}")
            # 构建品种->年度收益映射
            year_map = {}
            for y, results in all_results.items():
                for r in results:
                    year_map.setdefault(r['name'], {})[y] = r['return_pct']

            header = f"{'品种':<8}" + "".join(f" {y}年{'':>4}" for y in sorted(years))
            print(header)
            print("-" * (8 + 12 * len(years)))
            for name in sorted(year_map.keys(), key=lambda n: sum(year_map[n].values()), reverse=True):
                row = f"{name:<8}"
                for y in sorted(years):
                    pct = year_map[name].get(y, 0)
                    row += f" {pct:>9.2f}%"
                print(row)
    else:
        # 旧逻辑：最近一年，自动筛选模式
        end_d = date.today()
        start_d = end_d - timedelta(days=400)

        print("=" * 60)
        print("DC EZ Money Sniper 策略回测（自动筛选模式）")
        print(f"初始资金: {INITIAL_CAPITAL:,.0f}元")
        print(f"保证金上限: {MAX_MARGIN_RATIO*100:.0f}%")
        print(f"品种: {len(SYMBOL_CONFIG)}个期货品种 → 月线趋势自动筛选")
        print("时间: 最近一年")
        print("=" * 60)

        results_summary = []
        aggregated_results = []
        for symbol, config in SYMBOL_CONFIG.items():
            ts_code = config["ts_code_fmt"]
            print(f"\n{'─' * 50}")
            print(f"回测 {config['name']}({symbol}) - {ts_code}")
            print(f"{'─' * 50}")

            # 获取更多历史数据用于月线预热
            data_start = (start_d - timedelta(days=4*365)).strftime("%Y%m%d")
            try:
                df = md.get_daily(ts_code, start=data_start, end=end_d.strftime("%Y%m%d"))
            except Exception as e:
                print(f"  ❌ 获取数据失败: {e}")
                continue
            if df.empty:
                print(f"  ❌ 无数据")
                continue
            print(f"  获取到 {len(df)} 条日K数据 [{df['trade_date'].iloc[0]} ~ {df['trade_date'].iloc[-1]}]")

            # 生成月线趋势（带缓存）
            monthly_trend = build_monthly_trend_dates(df, ts_code=ts_code)

            # 统计趋势天数
            bt_start_str = start_d.strftime("%Y%m%d")
            bt_end_str = end_d.strftime("%Y%m%d")
            bt_trend_days = sum(1 for d, v in monthly_trend.items()
                               if v and d >= bt_start_str and d <= bt_end_str)
            if bt_trend_days == 0:
                print(f"  ⏭ 跳过 - 回测区间内无月线趋势信号")
                continue

            engine = DCBacktestEngine(
                capital=INITIAL_CAPITAL,
                contract_multiplier=config["contract_multiplier"],
                rate=config["rate"],
                slippage=config["slippage"],
                price_tick=config["price_tick"],
                vt_symbol=ts_code,
                margin_rate=config.get("margin_rate", 0.10),
                max_margin_ratio=MAX_MARGIN_RATIO,
                monthly_trend_dates=monthly_trend,
            )
            result = engine.run(df)
            print(f"  最终资金: {result['final_capital']:,.2f}")
            print(f"  总收益率: {result['total_return_pct']:.2f}%")
            print(f"  总交易数: {result['total_trades']}")
            print(f"  胜率: {result['win_rate'] * 100:.1f}%")
            print(f"  最大回撤: {result['max_drawdown']:.2f}%")
            print(f"  Sharpe: {result['sharpe_ratio']:.4f}")

            results_summary.append({
                "symbol": symbol, "name": config["name"],
                "return_pct": result["total_return_pct"],
                "trades": result["total_trades"],
                "win_rate": result["win_rate"],
                "max_dd": result["max_drawdown"],
            })
            aggregated_results.append({
                "symbol": symbol,
                "name": config["name"],
                "config": config,
                "result": result,
                "df": df,
            })

        print(f"\n{'=' * 60}")
        print("回测汇总")
        print(f"{'=' * 60}")
        print(f"{'品种':<8} {'收益率':>10} {'交易数':>8} {'胜率':>8} {'最大回撤':>10}")
        print("-" * 50)
        for r in results_summary:
            print(f"{r['name']:<8} {r['return_pct']:>9.2f}% {r['trades']:>8} "
                  f"{r['win_rate']*100:>7.1f}% {r['max_dd']:>9.2f}%")

        # 保存聚合结果
        if aggregated_results:
            try:
                agg_row_id = save_aggregated_to_dashboard_db(
                    aggregated_results,
                    start_date=start_d.strftime("%Y%m%d"),
                    end_date=end_d.strftime("%Y%m%d"),
                )
                print(f"\n  ✅ 聚合结果已写入 dashboard 数据库 (id={agg_row_id}, vt_symbol=ALL)")
            except Exception as e:
                print(f"\n  ❌ 聚合结果写入数据库失败: {e}")
                import traceback
                traceback.print_exc()

        print(f"\n✅ 共 {len(results_summary)} 个品种回测完成，结果已集成到 Dashboard")


if __name__ == "__main__":
    main()
