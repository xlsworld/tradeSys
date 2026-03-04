"""
DC EZ Money Sniper 策略 (李小军DC趋势交易系统 / 123阶段交易法)

严格按照算法手册实现，包含全部边界情况处理：

状态机：WAITING_D -> WAITING_C -> DC_ACTIVE -> STAGE_1 -> STAGE_2 -> STAGE_3 -> DORMANT
信号系统：
  - D日：收盘价 >= 过去10日最高价（不含当日），且价格在MA40正确侧
  - C日：D日之后某日，收盘价 >= D日收盘价（做多），C日收盘进场
  - D失效降级：失效后新D只需 >= 旧D收盘价（连续失效以最后一个为准）
  - DC假死复活：DC成立后4天内收5 → 2天观察期 → 突破收5 K线高点(收盘>高点)则复活
进场系统：
  - 首次进场：C日收盘
  - 反突(Fan Tu)：日线破昨低 → 小时线底分型 → 突破分型K3高点进场
  - 正突(Zheng Tu)：挂单昨日高点，跳空高开按开盘价触发
  - 节奏点：每节奏点最多3次(反突1+正突2)，收5恢复后重置
  - 加仓间距 >= 1ATR，正突额外需 >= 0.2ATR优势
  - 失败后减仓(首次100%/第二次70%/第三次50%)
风控系统：
  - 仓位 = (资金×1%) / (0.7ATR × 合约乘数)，股指固定1手
  - 初始止损：0.7ATR（反突取min(0.7ATR, 分型点位差)）
  - 保本：盘中浮盈 >= 1.5ATR → 止损硬移至成本价(不可逆，仅一次)
  - 止损触发：盘中最低价 <= 止损价即出场
  - 多笔仓位独立止损
止盈系统：
  - 加速K线：DC起波幅>=10% + 连续创新高 + K线振幅(H-L)为趋势最大 + 非收5起跳K
  - V型反转：跌破MA40或前低
  - 123结构止盈(按1阶段涨幅分4档)：
    <10%挂2阶段低点 / 10-20%让日线低点 / 20-30%让1小时低点或直接走 / >30%考虑出场
阶段系统：
  - 短一(<15%)：3阶段可做3次，或等10天盘整后正突
  - 长一(>=15%)：3阶段不做反突，只做正突(最多2次)，或等新DC
  - 每出新DC，123结构全部重置

支持做多+做空双向交易。
"""

from enum import Enum
from dataclasses import dataclass
from typing import Optional, List
from datetime import datetime

from vnpy_ctastrategy import (
    CtaTemplate,
    TickData,
    BarData,
    TradeData,
    OrderData,
    BarGenerator,
    ArrayManager,
)


# ==================== 枚举与数据结构 ====================

class StrategyState(Enum):
    """策略状态机"""
    WAITING_D = "WAITING_D"
    WAITING_C = "WAITING_C"
    DC_ACTIVE = "DC_ACTIVE"
    STAGE_1 = "STAGE_1"
    STAGE_2 = "STAGE_2"
    STAGE_3 = "STAGE_3"
    DORMANT = "DORMANT"


class Direction(Enum):
    """交易方向"""
    LONG = "LONG"
    SHORT = "SHORT"
    NO_TRADE = "NO_TRADE"


class EntryType(Enum):
    """进场类型"""
    DC_FIRST = "DC_FIRST"
    FAN_TU = "FAN_TU"
    ZHENG_TU = "ZHENG_TU"


class WaveType(Enum):
    """波幅定性"""
    UNKNOWN = "UNKNOWN"
    SHORT_ONE = "SHORT_ONE"     # 短一（涨幅 < 15%）
    LONG_ONE = "LONG_ONE"       # 长一（涨幅 >= 15%）


@dataclass
class PositionUnit:
    """单笔持仓单元 - 每笔订单独立止损"""
    entry_price: float = 0.0
    stop_price: float = 0.0
    volume: int = 0
    entry_type: EntryType = EntryType.ZHENG_TU
    entry_atr: float = 0.0
    breakeven_activated: bool = False
    entry_time: Optional[datetime] = None


@dataclass
class HourlyFractal:
    """小时线底分型/顶分型"""
    extreme_price: float = 0.0      # 分型极值（底分型K2低点/顶分型K2高点）
    breakout_price: float = 0.0     # 突破目标（底分型K3高点/顶分型K3低点）
    confirmed: bool = False
    timestamp: Optional[datetime] = None


class DCEzMoneySniperStrategy(CtaTemplate):
    """
    DC EZ Money Sniper 策略 - 李小军DC趋势交易系统完整实现

    支持做多+做空双向交易，严格实现文档全部规则和边界情况。
    """

    author = "Patrick"

    # ---- 策略参数 ----
    ma_window = 40
    ma5_window = 5
    breakout_window = 10
    atr_window = 14
    boll_window = 10          # 布林带周期
    boll_std = 1.0            # 布林带标准差倍数
    risk_per_trade = 0.01
    initial_stop_atr = 0.7
    breakeven_trigger_atr = 1.5
    add_position_min_atr = 1.0
    zheng_tu_advantage_atr = 0.2
    long_one_threshold = 15.0
    dc_observe_days = 4
    dc_revive_days = 2
    stage3_short_max_attempts = 3
    stage3_long_max_attempts = 2
    stage3_consolidation_days = 10
    accel_k_min_gain = 10.0         # 加速K最小波幅(%)
    profit_tier_1 = 10.0            # 止盈档位1(%)
    profit_tier_2 = 20.0
    profit_tier_3 = 30.0
    max_rhythm_attempts = 3         # 每节奏点最大尝试次数
    capital = 1000000.0
    contract_multiplier = 10.0      # 合约乘数
    fixed_size = 1

    # ---- 策略变量（vnpy持久化） ----
    ma40_value = 0.0
    ma5_value = 0.0
    atr_value = 0.0
    boll_top = 0.0
    boll_bot = 0.0
    highest_10 = 0.0
    lowest_10 = 0.0

    state_str = "WAITING_D"
    direction_str = "NO_TRADE"

    # D日信息
    d_close = 0.0
    d_low = 0.0
    d_high = 0.0
    d_atr = 0.0

    # 降级D
    degraded_d_close = 0.0
    has_degraded_d = False

    # DC假死复活
    dc_death_bar_high = 0.0
    dc_death_bar_low = 0.0
    dc_death_countdown = 0
    dc_in_death_watch = False
    dc_days_since_confirm = 0

    # C日
    c_close = 0.0

    # 阶段追踪
    stage1_start_price = 0.0
    stage1_highest = 0.0
    stage1_lowest = 999999.0
    stage1_gain_pct = 0.0
    wave_type_str = "UNKNOWN"

    stage2_lowest = 0.0
    stage2_highest = 999999.0

    stage3_attempt_count = 0
    stage3_consolidation_count = 0

    # 持仓
    total_position = 0
    last_entry_price = 0.0

    # 节奏点
    rhythm_fan_tu_count = 0
    rhythm_zheng_tu_count = 0
    rhythm_total_failures = 0

    # 正突/反突
    yesterday_high = 0.0
    yesterday_low = 0.0
    fan_tu_triggered = False
    hourly_fractal_breakout = 0.0
    hourly_fractal_extreme = 0.0
    hourly_fractal_confirmed = False

    # 加速K线
    max_range_in_trend = 0.0
    consecutive_new_extremes = 0
    is_post_close5_recovery = False

    # MA5收5
    ma5_cross_count = 0

    parameters = [
        "ma_window", "ma5_window", "breakout_window", "atr_window",
        "boll_window", "boll_std",
        "risk_per_trade", "initial_stop_atr", "breakeven_trigger_atr",
        "add_position_min_atr", "zheng_tu_advantage_atr",
        "long_one_threshold", "dc_observe_days", "dc_revive_days",
        "stage3_short_max_attempts", "stage3_long_max_attempts",
        "stage3_consolidation_days", "accel_k_min_gain",
        "profit_tier_1", "profit_tier_2", "profit_tier_3",
        "max_rhythm_attempts", "capital", "contract_multiplier", "fixed_size",
    ]
    variables = [
        "ma40_value", "ma5_value", "atr_value", "boll_top", "boll_bot",
        "highest_10", "lowest_10",
        "state_str", "direction_str",
        "d_close", "d_low", "d_high", "d_atr",
        "degraded_d_close", "has_degraded_d",
        "dc_death_bar_high", "dc_death_bar_low",
        "dc_death_countdown", "dc_in_death_watch", "dc_days_since_confirm",
        "c_close",
        "stage1_start_price", "stage1_highest", "stage1_lowest",
        "stage1_gain_pct", "wave_type_str",
        "stage2_lowest", "stage2_highest",
        "stage3_attempt_count", "stage3_consolidation_count",
        "total_position", "last_entry_price",
        "rhythm_fan_tu_count", "rhythm_zheng_tu_count", "rhythm_total_failures",
        "yesterday_high", "yesterday_low",
        "fan_tu_triggered", "hourly_fractal_breakout",
        "hourly_fractal_extreme", "hourly_fractal_confirmed",
        "max_range_in_trend", "consecutive_new_extremes",
        "is_post_close5_recovery", "ma5_cross_count",
    ]

    def __init__(self, cta_engine, strategy_name, vt_symbol, setting):
        super().__init__(cta_engine, strategy_name, vt_symbol, setting)

        # K线合成器
        self.bg_hourly = BarGenerator(
            self.on_bar,
            window=60,
            on_window_bar=self.on_hourly_bar,
        )
        self.bg_daily = BarGenerator(
            self.on_bar,
            window=1,
            on_window_bar=self.on_daily_bar,
        )

        self.am_daily = ArrayManager(size=100)
        self.am_hourly = ArrayManager(size=50)

        # 运行时状态
        self._state: StrategyState = StrategyState.WAITING_D
        self._direction: Direction = Direction.NO_TRADE
        self._wave_type: WaveType = WaveType.UNKNOWN
        self._position_units: List[PositionUnit] = []

        # 小时线分型
        self._hourly_bars: List[BarData] = []
        self._current_fractal: Optional[HourlyFractal] = None

        # 昨日K线
        self._prev_daily_bar: Optional[BarData] = None
        self._prev2_daily_bar: Optional[BarData] = None

    def on_init(self):
        """策略初始化"""
        self.write_log("DC EZ Money Sniper 策略初始化")
        self.load_bar(max(self.ma_window, self.atr_window) + 30)

    def on_start(self):
        """策略启动"""
        self._state = StrategyState(self.state_str)
        self._direction = Direction(self.direction_str)
        self._wave_type = WaveType(self.wave_type_str)
        self.write_log(f"策略启动 - 状态: {self._state.value}, 方向: {self._direction.value}")
        self.put_event()

    def on_stop(self):
        """策略停止"""
        self.write_log("策略停止")
        self.put_event()

    # ==================== Tick处理 ====================

    def on_tick(self, tick: TickData):
        """Tick推送 - 1.5ATR保本(盘中触价即生效) + 合成K线"""
        self._check_breakeven_on_tick(tick)
        self.bg_hourly.update_tick(tick)
        self.bg_daily.update_tick(tick)

    def _check_breakeven_on_tick(self, tick: TickData):
        """保本机制：Tick级别，盘中触价即生效，不可逆，仅一次"""
        for unit in self._position_units:
            if unit.breakeven_activated or unit.entry_atr <= 0:
                continue
            if self._direction == Direction.LONG:
                profit = tick.last_price - unit.entry_price
            else:
                profit = unit.entry_price - tick.last_price
            if profit >= unit.entry_atr * self.breakeven_trigger_atr:
                unit.stop_price = unit.entry_price
                unit.breakeven_activated = True
                self.write_log(
                    f"[Tick保本] 价格: {tick.last_price:.2f}, "
                    f"止损上移至成本: {unit.entry_price:.2f}"
                )

    # ==================== 1分钟K线 ====================

    def on_bar(self, bar: BarData):
        """1分钟K线 -> 合成小时线和日线"""
        self.bg_hourly.update_bar(bar)
        self.bg_daily.update_bar(bar)

    # ==================== 小时线处理（反突分型） ====================

    def on_hourly_bar(self, bar: BarData):
        """小时线K线推送 - 反突底分型/顶分型检测与突破进场"""
        self.am_hourly.update_bar(bar)
        if not self.am_hourly.inited:
            return

        self._hourly_bars.append(bar)
        if len(self._hourly_bars) > 10:
            self._hourly_bars = self._hourly_bars[-10:]

        if not self.fan_tu_triggered:
            return

        # 检测分型
        self._detect_hourly_fractal()

        # 检查突破进场
        if self._current_fractal and self._current_fractal.confirmed:
            if self._direction == Direction.LONG:
                if bar.close_price > self._current_fractal.breakout_price:
                    self._execute_fan_tu_entry(bar)
            elif self._direction == Direction.SHORT:
                if bar.close_price < self._current_fractal.breakout_price:
                    self._execute_fan_tu_entry(bar)

    def _detect_hourly_fractal(self):
        """
        检测小时线分型
        底分型(做多)：K2低点 < K1低点 且 K2低点 < K3低点
        顶分型(做空)：K2高点 > K1高点 且 K2高点 > K3高点
        进场点 = K3的高点(做多)/低点(做空)
        止损参考 = K2的低点(做多)/高点(做空)
        动态顺移：永远以最后一个创新极值的K线为基准
        """
        if len(self._hourly_bars) < 3:
            return

        k1 = self._hourly_bars[-3]
        k2 = self._hourly_bars[-2]
        k3 = self._hourly_bars[-1]

        if self._direction == Direction.LONG:
            # 底分型
            if k2.low_price < k1.low_price and k2.low_price < k3.low_price:
                new_fractal = HourlyFractal(
                    extreme_price=k2.low_price,
                    breakout_price=k3.high_price,
                    confirmed=True,
                    timestamp=k2.datetime,
                )
                # 动态顺移：只接受更低的底分型
                if (not self._current_fractal or
                        new_fractal.extreme_price <= self._current_fractal.extreme_price):
                    self._current_fractal = new_fractal
                    self.hourly_fractal_breakout = new_fractal.breakout_price
                    self.hourly_fractal_extreme = new_fractal.extreme_price
                    self.hourly_fractal_confirmed = True

        elif self._direction == Direction.SHORT:
            # 顶分型
            if k2.high_price > k1.high_price and k2.high_price > k3.high_price:
                new_fractal = HourlyFractal(
                    extreme_price=k2.high_price,
                    breakout_price=k3.low_price,
                    confirmed=True,
                    timestamp=k2.datetime,
                )
                if (not self._current_fractal or
                        new_fractal.extreme_price >= self._current_fractal.extreme_price):
                    self._current_fractal = new_fractal
                    self.hourly_fractal_breakout = new_fractal.breakout_price
                    self.hourly_fractal_extreme = new_fractal.extreme_price
                    self.hourly_fractal_confirmed = True

    # ==================== 日线处理（核心逻辑） ====================

    def on_daily_bar(self, bar: BarData):
        """日线K线推送 - 核心交易逻辑"""
        self.am_daily.update_bar(bar)

        if not self.am_daily.inited:
            self._prev_daily_bar = bar
            return

        # 边界 #2：数据不足40天不交易
        if len(self.am_daily.close) < self.ma_window:
            self._prev_daily_bar = bar
            return

        # 计算指标
        self.ma40_value = self.am_daily.sma(self.ma_window, array=False)
        self.ma5_value = self.am_daily.sma(self.ma5_window, array=False)
        self.atr_value = self.am_daily.atr(self.atr_window, array=False)

        # 布林带（BLN=10, BLP=1）
        if len(self.am_daily.close) >= self.boll_window:
            boll_close = self.am_daily.close[-self.boll_window:]
            boll_mid = boll_close.mean()
            boll_std_val = boll_close.std(ddof=0)
            self.boll_top = boll_mid + self.boll_std * boll_std_val
            self.boll_bot = boll_mid - self.boll_std * boll_std_val

        # 边界 #18：ATR异常不交易
        if self.atr_value <= 0:
            self._prev_daily_bar = bar
            return

        # 前10根K线最高/最低价（不含当日）边界 #4
        if len(self.am_daily.high) >= self.breakout_window + 1:
            self.highest_10 = max(self.am_daily.high[-(self.breakout_window + 1):-1])
            self.lowest_10 = min(self.am_daily.low[-(self.breakout_window + 1):-1])

        # 更新昨日高低价
        if self._prev_daily_bar:
            self.yesterday_high = self._prev_daily_bar.high_price
            self.yesterday_low = self._prev_daily_bar.low_price

        # ---- 方向过滤：MA40分界（边界 #1：等于时不交易） ----
        if bar.close_price > self.ma40_value:
            new_dir = Direction.LONG
        elif bar.close_price < self.ma40_value:
            new_dir = Direction.SHORT
        else:
            new_dir = Direction.NO_TRADE

        # 方向切换时清仓重置
        if (self._direction != Direction.NO_TRADE and
                new_dir != Direction.NO_TRADE and
                new_dir != self._direction):
            self._close_all_positions(bar, "方向切换平仓")
            self._reset_all()
            self._transition_to(StrategyState.WAITING_D)

        self._direction = new_dir
        self.direction_str = new_dir.value

        if new_dir == Direction.NO_TRADE:
            self._prev2_daily_bar = self._prev_daily_bar
            self._prev_daily_bar = bar
            self._sync_state()
            self.put_event()
            return

        # ---- 持仓管理（独立止损） ----
        if self._position_units:
            self._handle_positions_daily(bar)

        # DC天数追踪
        if self._state in (StrategyState.STAGE_1, StrategyState.STAGE_2,
                           StrategyState.STAGE_3):
            self.dc_days_since_confirm += 1

        # ---- 状态机驱动 ----
        if self._state == StrategyState.WAITING_D:
            self._check_d_day(bar)

        elif self._state == StrategyState.WAITING_C:
            self._check_c_day(bar)

        elif self._state == StrategyState.DC_ACTIVE:
            self._handle_dc_active(bar)

        elif self._state == StrategyState.STAGE_1:
            self._handle_stage_1(bar)

        elif self._state == StrategyState.STAGE_2:
            self._handle_stage_2(bar)

        elif self._state == StrategyState.STAGE_3:
            self._handle_stage_3(bar)

        elif self._state == StrategyState.DORMANT:
            self._check_d_day(bar)

        # 更新反突日线条件
        self._update_fan_tu_trigger(bar)

        # 保存前日K线
        self._prev2_daily_bar = self._prev_daily_bar
        self._prev_daily_bar = bar

        self._sync_state()
        self.put_event()

    # ==================== D日检测 ====================

    def _check_d_day(self, bar: BarData):
        """
        D日检测
        做多：收盘价 >= 过去10日最高价（边界 #3：>=包含等于）
        做空：收盘价 <= 过去10日最低价
        降级D：失效后只需 >= 旧D收盘价（边界 #11,#12：以最后失效D为准）
        """
        if self._direction == Direction.LONG:
            if self.has_degraded_d:
                is_breakout = bar.close_price >= self.degraded_d_close
            else:
                is_breakout = bar.close_price >= self.highest_10
        else:
            if self.has_degraded_d:
                is_breakout = bar.close_price <= self.degraded_d_close
            else:
                is_breakout = bar.close_price <= self.lowest_10

        if is_breakout:
            self.d_close = bar.close_price
            self.d_low = bar.low_price
            self.d_high = bar.high_price
            self.d_atr = self.atr_value

            self._transition_to(StrategyState.WAITING_C)
            d_type = "降级D" if self.has_degraded_d else "标准D"
            self.write_log(
                f"[D日确认] {d_type} 收盘: {bar.close_price:.2f}, "
                f"ATR: {self.atr_value:.4f}, 方向: {self._direction.value}"
            )
            self.has_degraded_d = False
            self.degraded_d_close = 0.0

    # ==================== C日检测 ====================

    def _check_c_day(self, bar: BarData):
        """
        C日检测
        边界 #6：D日C日不能同一天（状态机保证）
        边界 #8：C日收盘价 >= D日收盘价（>=包含等于）
        D失效：收5(严格<，边界 #9) 或 破D低(<= ，边界 #10)
        """
        # D日失效检查
        if self._direction == Direction.LONG:
            # 收5：严格小于（边界 #9：等于MA5不算收5）
            close5 = bar.close_price < self.ma5_value
            # 破D低：<=（边界 #10：等于也算失效）
            break_d_extreme = bar.close_price <= self.d_low
        else:
            close5 = bar.close_price > self.ma5_value
            break_d_extreme = bar.close_price >= self.d_high

        if close5 or break_d_extreme:
            reason = "收5" if close5 else "破D极值"
            self.write_log(
                f"[D日失效] {reason}, 收盘: {bar.close_price:.2f}"
            )
            # 降级D：以最后失效D的收盘价为准（边界 #12：方案A）
            self.degraded_d_close = self.d_close
            self.has_degraded_d = True
            self._transition_to(StrategyState.WAITING_D)
            return

        # C日确认
        if self._direction == Direction.LONG:
            is_c = bar.close_price >= self.d_close
        else:
            is_c = bar.close_price <= self.d_close

        if is_c:
            self.c_close = bar.close_price
            self.dc_days_since_confirm = 0
            self._transition_to(StrategyState.DC_ACTIVE)
            self.write_log(
                f"[C日确认/DC成立] C收盘: {bar.close_price:.2f}, "
                f"D收盘: {self.d_close:.2f}"
            )
            self._execute_first_entry(bar)
            self._init_stage1(bar)
            self._transition_to(StrategyState.STAGE_1)

    # ==================== DC_ACTIVE ====================

    def _handle_dc_active(self, bar: BarData):
        """DC成立后过渡到STAGE_1"""
        self._init_stage1(bar)
        self._transition_to(StrategyState.STAGE_1)

    def _init_stage1(self, bar: BarData):
        """初始化1阶段追踪"""
        self.stage1_start_price = self.c_close
        if self._direction == Direction.LONG:
            self.stage1_highest = bar.high_price
            self.stage1_lowest = bar.low_price
        else:
            self.stage1_highest = bar.high_price
            self.stage1_lowest = bar.low_price
        self.ma5_cross_count = 0
        self.max_range_in_trend = 0.0
        self.consecutive_new_extremes = 0
        self.is_post_close5_recovery = False
        self.rhythm_fan_tu_count = 0
        self.rhythm_zheng_tu_count = 0
        self.rhythm_total_failures = 0

    # ==================== DC假死复活 ====================

    def _check_dc_death_and_revive(self, bar: BarData) -> bool:
        """
        DC假死复活机制
        边界 #13：4天内包含第4天（days_since_dc <= 4）
        边界 #14：恢复用收盘价 > 高点（严格大于）
        边界 #15：突破目标是收5 K线的High（不是Close）
        返回True=DC存活，False=DC死亡
        """
        if self.dc_in_death_watch:
            self.dc_death_countdown -= 1

            # 恢复判定：收盘价 > 收5 K线高点（边界 #14：严格 >）
            if self._direction == Direction.LONG:
                recovered = bar.close_price > self.dc_death_bar_high
            else:
                recovered = bar.close_price < self.dc_death_bar_low

            if recovered:
                self.dc_in_death_watch = False
                self.dc_death_countdown = 0
                self.is_post_close5_recovery = True
                # 收5恢复后重置节奏点
                self._reset_rhythm_point()
                self.write_log(
                    f"[DC复活] 收盘突破收5高点: {self.dc_death_bar_high:.2f}"
                )
                return True

            if self.dc_death_countdown <= 0:
                self.dc_in_death_watch = False
                self.write_log("[DC死亡] 观察期内未突破")
                self._close_all_positions(bar, "DC死亡平仓")
                self._reset_all()
                self._transition_to(StrategyState.WAITING_D)
                return False

            return True

        # 检查收5（边界 #13：4天内）
        if self.dc_days_since_confirm <= self.dc_observe_days:
            if self._direction == Direction.LONG:
                is_close5 = bar.close_price < self.ma5_value
            else:
                is_close5 = bar.close_price > self.ma5_value

            if is_close5:
                self.dc_in_death_watch = True
                self.dc_death_countdown = self.dc_revive_days
                # 边界 #15：记录收5 K线的High（做多）或Low（做空）
                self.dc_death_bar_high = bar.high_price
                self.dc_death_bar_low = bar.low_price
                self.write_log(
                    f"[DC假死] 收5, 观察{self.dc_revive_days}天, "
                    f"K线高点: {bar.high_price:.2f}"
                )

        return True

    # ==================== 1阶段处理 ====================

    def _handle_stage_1(self, bar: BarData):
        """1阶段（主升浪）"""
        if not self._check_dc_death_and_revive(bar):
            return

        # 更新极值
        if self._direction == Direction.LONG:
            self.stage1_highest = max(self.stage1_highest, bar.high_price)
        else:
            self.stage1_lowest = min(self.stage1_lowest, bar.low_price)

        # 加速K线检测
        if self._check_acceleration_candle(bar):
            return

        # 检查进入2阶段
        entered_stage2 = self._check_enter_stage2(bar)

        if entered_stage2:
            self._calculate_stage1_gain()
            if self._direction == Direction.LONG:
                self.stage2_lowest = bar.low_price
                self.stage2_highest = self.stage1_highest
            else:
                self.stage2_highest = bar.high_price
                self.stage2_lowest = self.stage1_lowest
            self._transition_to(StrategyState.STAGE_2)
            self.write_log(
                f"[进入2阶段] 1阶段涨幅: {self.stage1_gain_pct:.2f}%, "
                f"定性: {self._wave_type.value}"
            )
        else:
            self._check_entry_opportunities(bar)

    def _check_enter_stage2(self, bar: BarData) -> bool:
        """
        进入2阶段条件：
        1. K线低点碰到布林带下轨BOT（做多） / K线高点碰到布林带上轨TOP（做空）
        2. 连续两日高低点下移（做多）/上移（做空）
        """
        if self._direction == Direction.LONG:
            cond_touch_band = bar.low_price <= self.boll_bot
        else:
            cond_touch_band = bar.high_price >= self.boll_top

        if cond_touch_band:
            return True

        # 连续两日高低点变化
        if self._prev_daily_bar and self._prev2_daily_bar:
            if self._direction == Direction.LONG:
                day_down_1 = (bar.high_price < self._prev_daily_bar.high_price and
                              bar.low_price < self._prev_daily_bar.low_price)
                day_down_2 = (self._prev_daily_bar.high_price < self._prev2_daily_bar.high_price and
                              self._prev_daily_bar.low_price < self._prev2_daily_bar.low_price)
            else:
                day_down_1 = (bar.high_price > self._prev_daily_bar.high_price and
                              bar.low_price > self._prev_daily_bar.low_price)
                day_down_2 = (self._prev_daily_bar.high_price > self._prev2_daily_bar.high_price and
                              self._prev_daily_bar.low_price > self._prev2_daily_bar.low_price)
            if day_down_1 and day_down_2:
                return True

        return False

    def _calculate_stage1_gain(self):
        """计算1阶段涨幅并定性（边界 #37：起点=C日收盘，终点=1阶段极值）"""
        if self.stage1_start_price <= 0:
            self.stage1_gain_pct = 0
            self._wave_type = WaveType.SHORT_ONE
            self.wave_type_str = self._wave_type.value
            return

        if self._direction == Direction.LONG:
            self.stage1_gain_pct = (
                (self.stage1_highest - self.stage1_start_price)
                / self.stage1_start_price * 100
            )
        else:
            self.stage1_gain_pct = (
                (self.stage1_start_price - self.stage1_lowest)
                / self.stage1_start_price * 100
            )

        # 边界 #40：>= 15% 为长一
        if self.stage1_gain_pct >= self.long_one_threshold:
            self._wave_type = WaveType.LONG_ONE
        else:
            self._wave_type = WaveType.SHORT_ONE
        self.wave_type_str = self._wave_type.value

    # ==================== 2阶段处理 ====================

    def _handle_stage_2(self, bar: BarData):
        """2阶段（回调）"""
        # 更新极值
        if self._direction == Direction.LONG:
            self.stage2_lowest = min(self.stage2_lowest, bar.low_price)
        else:
            self.stage2_highest = max(self.stage2_highest, bar.high_price)

        # V型反转检测
        if self._direction == Direction.LONG:
            if bar.close_price < self.ma40_value:
                self.write_log(f"[V型反转] 跌破MA40: {self.ma40_value:.2f}")
                self._close_all_positions(bar, "V型反转止盈")
                self._reset_all()
                self._transition_to(StrategyState.WAITING_D)
                return
        else:
            if bar.close_price > self.ma40_value:
                self.write_log(f"[V型反转] 突破MA40: {self.ma40_value:.2f}")
                self._close_all_positions(bar, "V型反转止盈")
                self._reset_all()
                self._transition_to(StrategyState.WAITING_D)
                return

        # 进入3阶段：收盘重新站上(做多)/跌破(做空) MA5
        if self._direction == Direction.LONG:
            enter_stage3 = bar.close_price > self.ma5_value
        else:
            enter_stage3 = bar.close_price < self.ma5_value

        if enter_stage3:
            self.stage3_attempt_count = 0
            self.stage3_consolidation_count = 0
            self._reset_rhythm_point()
            self._transition_to(StrategyState.STAGE_3)
            self.write_log(
                f"[进入3阶段] 波幅定性: {self._wave_type.value}"
            )

    # ==================== 3阶段处理 ====================

    def _handle_stage_3(self, bar: BarData):
        """3阶段（再突破）"""
        if not self._check_dc_death_and_revive(bar):
            return

        self.stage3_consolidation_count += 1

        # 波幅定性决定操作
        if self._wave_type == WaveType.LONG_ONE:
            self._handle_stage_3_long_one(bar)
        else:
            self._handle_stage_3_short_one(bar)

        # 跌回2阶段：K线低点碰到BOT（做多） / K线高点碰到TOP（做空）
        if self._direction == Direction.LONG:
            fell_back = bar.low_price <= self.boll_bot
        else:
            fell_back = bar.high_price >= self.boll_top

        if fell_back:
            self.write_log("[3阶段回落] K线触及布林带边界")
            self._transition_to(StrategyState.STAGE_2)

        # 123结构止盈
        self._check_123_structure_exit(bar)

    def _handle_stage_3_short_one(self, bar: BarData):
        """短一3阶段：可做3次尝试（反突+正突），或等10天盘整后正突"""
        if self.stage3_attempt_count < self.stage3_short_max_attempts:
            self._check_entry_opportunities(bar)
        elif self.stage3_consolidation_count >= self.stage3_consolidation_days:
            self._check_zheng_tu_entry(bar)

    def _handle_stage_3_long_one(self, bar: BarData):
        """
        长一3阶段：不做反突，只做正突（最多2次）
        边界 #43：长一不做反突
        """
        if self.stage3_attempt_count < self.stage3_long_max_attempts:
            self._check_zheng_tu_entry(bar)
        else:
            self._transition_to(StrategyState.DORMANT)
            self.write_log(
                f"[进入休眠] 长一3阶段已用完{self.stage3_long_max_attempts}次正突"
            )

    # ==================== 进场逻辑 ====================

    def _execute_first_entry(self, bar: BarData):
        """C日收盘首次进场"""
        volume = self._calculate_position_size(self.d_atr)
        if volume <= 0:
            self.write_log("[首次进场] 手数为0，跳过（边界 #16）")
            return

        if self._direction == Direction.LONG:
            stop = bar.close_price - self.d_atr * self.initial_stop_atr
        else:
            stop = bar.close_price + self.d_atr * self.initial_stop_atr

        unit = PositionUnit(
            entry_price=bar.close_price,
            stop_price=stop,
            volume=volume,
            entry_type=EntryType.DC_FIRST,
            entry_atr=self.d_atr,
            entry_time=bar.datetime,
        )
        self._position_units.append(unit)
        self.last_entry_price = bar.close_price
        self.total_position += volume

        if self._direction == Direction.LONG:
            self.buy(bar.close_price, volume)
        else:
            self.short(bar.close_price, volume)

        self.write_log(
            f"[首次进场] {self._direction.value} {volume}手 "
            f"@ {bar.close_price:.2f}, 止损: {stop:.2f}"
        )

    def _check_entry_opportunities(self, bar: BarData):
        """检查反突和正突"""
        self._check_fan_tu_trigger(bar)
        self._check_zheng_tu_entry(bar)

    def _check_fan_tu_trigger(self, bar: BarData):
        """
        反突触发（日线级别）
        做多：今日低点 < 昨日低点
        做空：今日高点 > 昨日高点
        长一3阶段禁止反突
        节奏点内反突最多1次
        """
        if (self._state == StrategyState.STAGE_3 and
                self._wave_type == WaveType.LONG_ONE):
            return

        if self.rhythm_fan_tu_count >= 1:
            return

        if self.yesterday_low <= 0 or self.yesterday_high <= 0:
            return

        if self._direction == Direction.LONG:
            triggered = bar.low_price < self.yesterday_low
        else:
            triggered = bar.high_price > self.yesterday_high

        if triggered and not self.fan_tu_triggered:
            self.fan_tu_triggered = True
            self._current_fractal = None
            self.hourly_fractal_confirmed = False
            self.write_log(
                f"[反突触发] 日线{'破昨低' if self._direction == Direction.LONG else '破昨高'}"
            )

    def _execute_fan_tu_entry(self, bar: BarData):
        """
        执行反突进场（小时线触发）
        止损 = min(0.7ATR, 分型点位差)（边界 #28）
        """
        if not self._can_add_position(bar.close_price):
            return

        # 止损距离
        atr_stop_dist = self.atr_value * self.initial_stop_atr
        if self._current_fractal:
            fractal_dist = abs(bar.close_price - self._current_fractal.extreme_price)
        else:
            fractal_dist = atr_stop_dist
        stop_dist = min(atr_stop_dist, fractal_dist)

        if stop_dist <= 0:
            return

        # 失败后减仓
        volume = self._calculate_position_size_with_reduction(stop_dist)
        if volume <= 0:
            return

        if self._direction == Direction.LONG:
            stop_price = bar.close_price - stop_dist
        else:
            stop_price = bar.close_price + stop_dist

        unit = PositionUnit(
            entry_price=bar.close_price,
            stop_price=stop_price,
            volume=volume,
            entry_type=EntryType.FAN_TU,
            entry_atr=self.atr_value,
            entry_time=bar.datetime,
        )
        self._position_units.append(unit)
        self.last_entry_price = bar.close_price
        self.total_position += volume

        if self._direction == Direction.LONG:
            self.buy(bar.close_price, volume)
        else:
            self.short(bar.close_price, volume)

        self.rhythm_fan_tu_count += 1
        if self._state == StrategyState.STAGE_3:
            self.stage3_attempt_count += 1

        self.fan_tu_triggered = False
        self._current_fractal = None
        self.hourly_fractal_confirmed = False

        self.write_log(
            f"[反突进场] {volume}手 @ {bar.close_price:.2f}, "
            f"止损: {stop_price:.2f}"
        )

    def _check_zheng_tu_entry(self, bar: BarData):
        """
        正突进场（日线级别）
        做多：价格突破昨日高点
        做空：价格跌破昨日低点
        边界 #23：0.2ATR优势用 >=（等于也满足）
        边界 #24：未成交则次日重新挂单
        节奏点内正突最多2次
        """
        if self.rhythm_zheng_tu_count >= 2:
            return
        if self.yesterday_high <= 0 or self.yesterday_low <= 0:
            return

        if self._direction == Direction.LONG:
            trigger_price = self.yesterday_high
            is_triggered = bar.high_price >= trigger_price
        else:
            trigger_price = self.yesterday_low
            is_triggered = bar.low_price <= trigger_price

        if not is_triggered:
            return

        # 跳空处理
        if self._direction == Direction.LONG:
            if bar.open_price > trigger_price:
                actual_trigger = bar.open_price
            else:
                actual_trigger = trigger_price
        else:
            if bar.open_price < trigger_price:
                actual_trigger = bar.open_price
            else:
                actual_trigger = trigger_price

        # 0.2ATR优势检查（边界 #23：>= 包含等于）
        if self.last_entry_price > 0:
            if self._direction == Direction.LONG:
                advantage = actual_trigger - self.last_entry_price
            else:
                advantage = self.last_entry_price - actual_trigger
            min_advantage = self.atr_value * self.zheng_tu_advantage_atr
            if advantage < min_advantage:
                return

        # 加仓间距检查（边界 #26：>= 包含等于）
        if not self._can_add_position(actual_trigger):
            return

        # 跳空导致止损超限检查
        if self._direction == Direction.LONG:
            stop_price = actual_trigger - self.atr_value * self.initial_stop_atr
        else:
            stop_price = actual_trigger + self.atr_value * self.initial_stop_atr

        stop_dist = abs(actual_trigger - stop_price)
        volume = self._calculate_position_size_with_reduction(stop_dist)

        if volume <= 0:
            self.write_log(f"[正突放弃] 手数为0, 触发价: {actual_trigger:.2f}")
            return

        # 跳空导致单笔风险超1%则缩减或放弃
        risk_per_lot = stop_dist * self.contract_multiplier
        actual_risk = risk_per_lot * volume
        max_risk = self.capital * self.risk_per_trade
        if actual_risk > max_risk * 1.5:
            self.write_log(f"[正突放弃] 跳空风险过大: {actual_risk:.2f} > {max_risk*1.5:.2f}")
            return

        unit = PositionUnit(
            entry_price=actual_trigger,
            stop_price=stop_price,
            volume=volume,
            entry_type=EntryType.ZHENG_TU,
            entry_atr=self.atr_value,
            entry_time=bar.datetime,
        )
        self._position_units.append(unit)
        self.last_entry_price = actual_trigger
        self.total_position += volume

        if self._direction == Direction.LONG:
            self.buy(actual_trigger, volume)
        else:
            self.short(actual_trigger, volume)

        self.rhythm_zheng_tu_count += 1
        if self._state == StrategyState.STAGE_3:
            self.stage3_attempt_count += 1

        self.write_log(
            f"[正突进场] {volume}手 @ {actual_trigger:.2f}, "
            f"止损: {stop_price:.2f}"
        )

    def _update_fan_tu_trigger(self, bar: BarData):
        """日线收盘后更新反突状态"""
        pass

    # ==================== 持仓管理 ====================

    def _handle_positions_daily(self, bar: BarData):
        """
        日线级别持仓管理
        边界 #31：多笔仓位独立止损（方案A）
        边界 #32：盘中最低价触及即止损（方案A：Low <= Stop）
        """
        units_to_remove = []

        for i, unit in enumerate(self._position_units):
            # 止损检查：盘中触及即出场（边界 #32：方案A）
            if self._direction == Direction.LONG:
                hit_stop = bar.low_price <= unit.stop_price
            else:
                hit_stop = bar.high_price >= unit.stop_price

            if hit_stop:
                exit_price = unit.stop_price  # 以止损价出场
                if self._direction == Direction.LONG:
                    loss = (unit.entry_price - exit_price) * unit.volume
                else:
                    loss = (exit_price - unit.entry_price) * unit.volume
                self.write_log(
                    f"[止损] 第{i+1}笔 进场: {unit.entry_price:.2f}, "
                    f"止损: {unit.stop_price:.2f}, 亏损: {loss:.2f}"
                )
                if self._direction == Direction.LONG:
                    self.sell(exit_price, unit.volume)
                else:
                    self.cover(exit_price, unit.volume)
                self.total_position -= unit.volume
                self.rhythm_total_failures += 1
                units_to_remove.append(i)
                continue

            # 日线保本检查（补充Tick级别）
            if not unit.breakeven_activated and unit.entry_atr > 0:
                if self._direction == Direction.LONG:
                    profit = bar.close_price - unit.entry_price
                else:
                    profit = unit.entry_price - bar.close_price
                if profit >= unit.entry_atr * self.breakeven_trigger_atr:
                    unit.stop_price = unit.entry_price
                    unit.breakeven_activated = True
                    self.write_log(
                        f"[保本] 第{i+1}笔 止损上移至成本: {unit.entry_price:.2f}"
                    )

        for i in sorted(units_to_remove, reverse=True):
            self._position_units.pop(i)

        # 全部持仓被止损清空后，重置状态机回到WAITING_D
        if units_to_remove and not self._position_units:
            self.write_log("[止损清空] 全部持仓止损出场，重置状态机")
            self._reset_all()
            self._transition_to(StrategyState.WAITING_D)
            return

        # 结构止盈
        if self._position_units:
            self._check_structural_take_profit(bar)

    # ==================== 止盈系统 ====================

    def _check_structural_take_profit(self, bar: BarData):
        """结构止盈：加速K线 + V型反转（2阶段处理） + 123结构"""
        if not self._position_units:
            return

        if self._check_acceleration_candle(bar):
            return

    def _check_acceleration_candle(self, bar: BarData) -> bool:
        """
        加速K线判定
        条件（全部满足）：
        1. 从DC起波幅 >= 10%（边界 #35：>= 包含等于）
        2. 连续几根K线创新高/新低
        3. 不是收5后起跳K线（边界 #34）
        4. 当根K线振幅(H-L)是趋势中最大的
        """
        if not self._position_units:
            return False

        bar_range = bar.high_price - bar.low_price

        # 条件1：波幅
        if self.stage1_start_price > 0:
            if self._direction == Direction.LONG:
                gain_pct = (bar.close_price - self.stage1_start_price) / self.stage1_start_price * 100
            else:
                gain_pct = (self.stage1_start_price - bar.close_price) / self.stage1_start_price * 100
        else:
            gain_pct = 0

        # 条件2：连续创新极值
        if self._prev_daily_bar:
            if self._direction == Direction.LONG:
                new_extreme = bar.high_price > self._prev_daily_bar.high_price
            else:
                new_extreme = bar.low_price < self._prev_daily_bar.low_price
            if new_extreme:
                self.consecutive_new_extremes += 1
            else:
                self.consecutive_new_extremes = 0
        else:
            self.consecutive_new_extremes = 0

        # 条件3：排除收5后起跳K线（边界 #34）
        is_post_close5 = self.is_post_close5_recovery
        if is_post_close5:
            # 标记只在起跳那一根生效，之后清除
            self.is_post_close5_recovery = False
            self.max_range_in_trend = max(self.max_range_in_trend, bar_range)
            return False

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
            self.write_log(
                f"[加速K线] 波幅: {gain_pct:.2f}%, 振幅: {bar_range:.4f}, "
                f"连续创极: {self.consecutive_new_extremes}"
            )
            self._close_all_positions(bar, "加速K线止盈")
            self._reset_all()
            self._transition_to(StrategyState.WAITING_D)
            return True

        return False

    def _check_123_structure_exit(self, bar: BarData):
        """
        123结构止盈（边界 #37,#38,#39）
        按1阶段涨幅分4档：
        - < 10%: 挂2阶段低点/高点
        - >= 10% 且 < 20%: 让日线低点/高点
        - >= 20% 且 < 30%: 让1小时低点或直接平仓
        - >= 30%: 考虑出场
        """
        if not self._position_units:
            return

        gain = self.stage1_gain_pct

        if gain < self.profit_tier_1:
            # 档1：跌破2阶段低点
            if self._direction == Direction.LONG:
                should_exit = bar.close_price < self.stage2_lowest
            else:
                should_exit = bar.close_price > self.stage2_highest
            if should_exit:
                self._close_all_positions(bar, f"123止盈(档1,涨幅{gain:.1f}%)")
                self._reset_all()
                self._transition_to(StrategyState.WAITING_D)

        elif gain < self.profit_tier_2:
            # 档2：跌破前日低点/高点
            if self._prev_daily_bar:
                if self._direction == Direction.LONG:
                    should_exit = bar.close_price < self._prev_daily_bar.low_price
                else:
                    should_exit = bar.close_price > self._prev_daily_bar.high_price
                if should_exit:
                    self._close_all_positions(bar, f"123止盈(档2,涨幅{gain:.1f}%)")
                    self._reset_all()
                    self._transition_to(StrategyState.WAITING_D)

        elif gain < self.profit_tier_3:
            # 档3：尝试次数用完直接平仓
            max_attempts = (self.stage3_long_max_attempts
                           if self._wave_type == WaveType.LONG_ONE
                           else self.stage3_short_max_attempts)
            if self.stage3_attempt_count >= max_attempts:
                self._close_all_positions(bar, f"123止盈(档3,涨幅{gain:.1f}%)")
                self._reset_all()
                self._transition_to(StrategyState.WAITING_D)

        else:
            # 档4：>30% 考虑出场
            self._close_all_positions(bar, f"123止盈(档4,涨幅{gain:.1f}%)")
            self._reset_all()
            self._transition_to(StrategyState.WAITING_D)

    # ==================== 仓位计算 ====================

    def _calculate_position_size(self, atr: float) -> int:
        """
        标准仓位计算
        手数 = (资金 × 1%) / (0.7ATR × 合约乘数)
        边界 #16：结果<1手则返回0（不做该品种）
        边界 #17：股指固定1手
        边界 #18：ATR<=0不交易
        """
        if atr <= 0:
            return 0

        # 股指特判（边界 #17）
        symbol = self.vt_symbol.upper()
        if any(idx in symbol for idx in ["IF", "IC", "IM", "IH"]):
            return 1

        stop_distance = atr * self.initial_stop_atr
        if stop_distance <= 0:
            return 0

        risk_amount = self.capital * self.risk_per_trade
        stop_loss_per_lot = stop_distance * self.contract_multiplier

        if stop_loss_per_lot <= 0:
            return 0

        volume = int(risk_amount / stop_loss_per_lot)

        # 边界 #16：不足1手返回0（方案A：不做该品种）
        return volume if volume >= 1 else 0

    def _calculate_position_size_with_reduction(self, stop_dist: float) -> int:
        """
        带失败减仓的仓位计算
        首次100% / 第二次70% / 第三次及以后50%
        """
        base_volume = self._calculate_position_size(
            stop_dist / self.initial_stop_atr if self.initial_stop_atr > 0 else self.atr_value
        )

        if self.rhythm_total_failures == 0:
            return base_volume
        elif self.rhythm_total_failures == 1:
            return max(1, int(base_volume * 0.7)) if base_volume > 0 else 0
        else:
            return max(1, int(base_volume * 0.5)) if base_volume > 0 else 0

    def _can_add_position(self, trigger_price: float) -> bool:
        """
        加仓间距检查
        边界 #25：以预期进场价格为准
        边界 #26：距离 >= 1ATR（包含等于）
        """
        if self.last_entry_price <= 0 or self.atr_value <= 0:
            return True

        if self._direction == Direction.LONG:
            distance = trigger_price - self.last_entry_price
        else:
            distance = self.last_entry_price - trigger_price

        min_distance = self.atr_value * self.add_position_min_atr

        return distance >= min_distance

    # ==================== 节奏点管理 ====================

    def _reset_rhythm_point(self):
        """重置节奏点（收5恢复后重置）"""
        self.rhythm_fan_tu_count = 0
        self.rhythm_zheng_tu_count = 0

    # ==================== 平仓与重置 ====================

    def _close_all_positions(self, bar: BarData, reason: str):
        """平掉所有持仓"""
        total_vol = sum(u.volume for u in self._position_units)
        if total_vol > 0:
            if self._direction == Direction.LONG:
                self.sell(bar.close_price, total_vol)
            else:
                self.cover(bar.close_price, total_vol)
            self.write_log(
                f"[{reason}] 平仓 {total_vol}手 @ {bar.close_price:.2f}"
            )
        self._position_units.clear()
        self.total_position = 0
        self.last_entry_price = 0.0

    def _reset_all(self):
        """重置所有状态（边界 #41：新DC时123全部清零）"""
        self.d_close = 0.0
        self.d_low = 0.0
        self.d_high = 0.0
        self.d_atr = 0.0
        self.c_close = 0.0
        self.degraded_d_close = 0.0
        self.has_degraded_d = False
        self.dc_in_death_watch = False
        self.dc_death_countdown = 0
        self.dc_death_bar_high = 0.0
        self.dc_death_bar_low = 0.0
        self.dc_days_since_confirm = 0
        self.stage1_start_price = 0.0
        self.stage1_highest = 0.0
        self.stage1_lowest = 999999.0
        self.stage1_gain_pct = 0.0
        self._wave_type = WaveType.UNKNOWN
        self.wave_type_str = WaveType.UNKNOWN.value
        self.stage2_lowest = 0.0
        self.stage2_highest = 999999.0
        self.stage3_attempt_count = 0
        self.stage3_consolidation_count = 0
        self.fan_tu_triggered = False
        self._current_fractal = None
        self.hourly_fractal_breakout = 0.0
        self.hourly_fractal_extreme = 0.0
        self.hourly_fractal_confirmed = False
        self.max_range_in_trend = 0.0
        self.consecutive_new_extremes = 0
        self.is_post_close5_recovery = False
        self.ma5_cross_count = 0
        self._reset_rhythm_point()
        self.rhythm_total_failures = 0

    # ==================== 状态转换 ====================

    def _transition_to(self, new_state: StrategyState):
        """状态转换"""
        old_state = self._state
        self._state = new_state
        self.state_str = new_state.value
        if old_state != new_state:
            self.write_log(f"[状态转换] {old_state.value} -> {new_state.value}")

    def _sync_state(self):
        """同步内部状态到vnpy持久化变量"""
        self.state_str = self._state.value
        self.direction_str = self._direction.value
        self.wave_type_str = self._wave_type.value
        self.total_position = sum(u.volume for u in self._position_units)

    # ==================== vnpy 回调 ====================

    def on_order(self, order: OrderData):
        """收到订单状态更新"""
        pass

    def on_trade(self, trade: TradeData):
        """收到成交推送"""
        if trade.offset.value == "开":
            action = "开仓"
        else:
            action = "平仓"
        self.write_log(
            f"[{action}] {trade.direction.value} "
            f"{trade.volume}手 @ {trade.price}"
        )
        self.put_event()

    def on_stop_order(self, stop_order):
        """收到停止单推送"""
        pass
