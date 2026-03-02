"""
MA40突破 + ATR动态止损止盈策略

策略规则：
1. 股价在MA40上方
2. 当日收盘价 > 前10个K线最高价最大值（D日）
3. 下一个交易日（C日）收盘价 > D日收盘价，在C日收盘开仓
4. 初始止损：-0.7 ATR
5. 移动止盈：盈利达到1.5 ATR后，上调止损到1.0 ATR
6. 止盈目标：2.0 ATR
"""

from vnpy_ctastrategy import (
    CtaTemplate,
    TickData,
    BarData,
    TradeData,
    OrderData,
    BarGenerator,
    ArrayManager,
)


class MA40BreakoutATRStrategy(CtaTemplate):
    """
    MA40突破 + ATR动态止损止盈策略
    
    参数：
    - ma_window: MA均线周期（默认40）
    - breakout_window: 突破窗口（默认10）
    - atr_window: ATR计算窗口（默认14）
    - initial_stop_atr: 初始止损ATR倍数（默认0.7）
    - trailing_trigger_atr: 移动止盈触发ATR倍数（默认1.5）
    - trailing_stop_atr: 移动止损ATR倍数（默认1.0）
    - take_profit_atr: 止盈目标ATR倍数（默认2.0）
    - fixed_size: 固定交易手数
    """
    
    author = "Patrick"
    
    # 策略参数
    ma_window = 40
    breakout_window = 10
    atr_window = 14
    initial_stop_atr = 0.7
    trailing_trigger_atr = 1.5
    trailing_stop_atr = 1.0
    take_profit_atr = 2.0
    fixed_size = 1
    
    # 策略变量
    ma40 = 0.0
    atr = 0.0
    highest_10 = 0.0  # 前10根K线最高价最大值
    
    # D日状态追踪
    d_day_high = 0.0        # D日的最高价（前10根K线最高）
    d_day_close = 0.0       # D日的收盘价
    d_day_atr = 0.0         # D日的ATR值
    d_day_ma40 = 0.0        # D日的MA40
    is_d_day = False        # 当前是否是D日
    d_day_confirmed = False # D日是否已确认
    
    # 入场追踪
    entry_price = 0.0
    stop_price = 0.0
    highest_price = 0.0     # 持仓期间最高价（用于移动止盈）
    trailing_activated = False  # 移动止盈是否已激活
    
    parameters = [
        "ma_window", "breakout_window", "atr_window",
        "initial_stop_atr", "trailing_trigger_atr", 
        "trailing_stop_atr", "take_profit_atr", "fixed_size"
    ]
    variables = [
        "ma40", "atr", "highest_10", 
        "d_day_high", "d_day_close", "d_day_atr", "d_day_ma40",
        "is_d_day", "d_day_confirmed",
        "entry_price", "stop_price", "highest_price", "trailing_activated"
    ]
    
    def __init__(self, cta_engine, strategy_name, vt_symbol, setting):
        super().__init__(cta_engine, strategy_name, vt_symbol, setting)
        self.bg = BarGenerator(self.on_bar)
        self.am = ArrayManager()
    
    def on_init(self):
        """策略初始化"""
        self.write_log("MA40突破+ATR策略初始化")
        # 需要足够数据：MA40 + 突破窗口10 + ATR14
        self.load_bar(max(self.ma_window, self.breakout_window, self.atr_window) + 20)
    
    def on_start(self):
        """策略启动"""
        self.write_log("策略启动")
        self.put_event()
    
    def on_stop(self):
        """策略停止"""
        self.write_log("策略停止")
        self.put_event()
    
    def on_tick(self, tick: TickData):
        """收到Tick推送"""
        self.bg.update_tick(tick)
    
    def on_bar(self, bar: BarData):
        """
        收到K线推送 - 核心交易逻辑
        """
        self.am.update_bar(bar)
        
        if not self.am.inited:
            return
        
        # 计算技术指标
        self.ma40 = self.am.sma(self.ma_window, array=False)
        self.atr = self.am.atr(self.atr_window, array=False)
        
        # 计算前10根K线最高价的最大值
        self.highest_10 = max(self.am.high[-self.breakout_window:])
        
        # 持仓处理：止损止盈逻辑
        if self.pos > 0:
            self._handle_long_position(bar)
        
        # 空仓处理：寻找入场机会
        elif self.pos == 0:
            self._check_entry_signal(bar)
        
        self.put_event()
    
    def _check_entry_signal(self, bar: BarData):
        """检查入场信号"""
        
        # 条件1：股价必须在MA40上方
        if bar.close_price <= self.ma40:
            self._reset_d_day()
            return
        
        # 条件2：当日收盘价 > 前10根K线最高价最大值
        if bar.close_price > self.highest_10:
            # D日确认
            if not self.d_day_confirmed:
                self.d_day_high = self.highest_10
                self.d_day_close = bar.close_price
                self.d_day_atr = self.atr
                self.d_day_ma40 = self.ma40
                self.is_d_day = True
                self.d_day_confirmed = True
                
                self.write_log(
                    f"D日确认 - 收盘价: {bar.close_price:.2f}, "
                    f"前10高: {self.highest_10:.2f}, MA40: {self.ma40:.2f}, ATR: {self.atr:.2f}"
                )
        else:
            # 如果D日已经确认，但当前不是C日（因为C日收盘未创新高），等待下一天
            if self.d_day_confirmed and not self.is_d_day:
                pass
    
    def _handle_long_position(self, bar: BarData):
        """处理多头持仓"""
        
        # 更新持仓期间最高价
        self.highest_price = max(self.highest_price, bar.high_price)
        
        # 计算浮动盈亏（以ATR为单位）
        current_profit_atr = (bar.close_price - self.entry_price) / self.d_day_atr if self.d_day_atr > 0 else 0
        
        # 检查是否达到移动止盈触发条件（1.5 ATR）
        if not self.trailing_activated and current_profit_atr >= self.trailing_trigger_atr:
            self.trailing_activated = True
            # 上调止损到1.0 ATR
            new_stop = self.entry_price + self.d_day_atr * self.trailing_stop_atr
            self.stop_price = max(self.stop_price, new_stop)
            self.write_log(
                f"移动止盈激活 - 当前盈利: {current_profit_atr:.2f}ATR, "
                f"新止损: {self.stop_price:.2f}"
            )
        
        # 止盈检查：达到2.0 ATR目标
        if current_profit_atr >= self.take_profit_atr:
            self.write_log(f"止盈触发 - 盈利: {current_profit_atr:.2f}ATR")
            self.sell(bar.close_price, abs(self.pos))
            self._reset_position_vars()
            return
        
        # 止损检查
        if bar.close_price <= self.stop_price:
            loss_atr = (self.entry_price - bar.close_price) / self.d_day_atr if self.d_day_atr > 0 else 0
            self.write_log(f"止损触发 - 亏损: {loss_atr:.2f}ATR")
            self.sell(bar.close_price, abs(self.pos))
            self._reset_position_vars()
    
    def on_bar_next_day(self, bar: BarData):
        """
        处理跨日逻辑 - 检查C日条件
        这个方法需要在日K线收盘后、下根K线开盘前调用
        """
        pass
    
    def on_bar(self, bar: BarData):
        """
        重写on_bar，处理D日和C日逻辑
        """
        self.am.update_bar(bar)
        
        if not self.am.inited:
            return
        
        # 计算技术指标
        self.ma40 = self.am.sma(self.ma_window, array=False)
        self.atr = self.am.atr(self.atr_window, array=False)
        
        # 需要足够数据计算前10根K线最高价
        if len(self.am.high) < self.breakout_window + 1:
            return
        
        # 计算前10根K线最高价的最大值（不包括当前K线）
        self.highest_10 = max(self.am.high[-(self.breakout_window+1):-1])
        
        # 持仓处理
        if self.pos > 0:
            self._handle_long_position(bar)
        
        # 空仓入场逻辑
        elif self.pos == 0:
            self._check_d_day_and_c_day(bar)
        
        self.put_event()
    
    def _check_d_day_and_c_day(self, bar: BarData):
        """
        检查D日和C日条件
        D日：收盘 > 前10根K线最高，且 > MA40
        C日：收盘 > D日收盘
        """
        # 检查D日条件
        condition_ma = bar.close_price > self.ma40
        condition_breakout = bar.close_price > self.highest_10
        
        if condition_ma and condition_breakout:
            # 这是D日
            if not self.d_day_confirmed:
                self.d_day_high = self.highest_10
                self.d_day_close = bar.close_price
                self.d_day_atr = self.atr
                self.d_day_ma40 = self.ma40
                self.d_day_confirmed = True
                self.is_d_day = True
                
                self.write_log(
                    f"[D日确认] 收盘: {bar.close_price:.2f}, "
                    f"前10高: {self.highest_10:.2f}, MA40: {self.ma40:.2f}, ATR: {self.atr:.4f}"
                )
        else:
            # 不是D日，但检查是否是C日
            if self.d_day_confirmed and self.is_d_day:
                # 昨天是D日，今天是C日
                self.is_d_day = False  # 标记D日已过
            
            elif self.d_day_confirmed and not self.is_d_day:
                # C日检查：收盘 > D日收盘
                if bar.close_price > self.d_day_close:
                    # C日满足，开仓！
                    self._open_long_position(bar)
                else:
                    # C日不满足，重置等待
                    self.write_log(
                        f"[C日不满足] 收盘: {bar.close_price:.2f} <= D日收盘: {self.d_day_close:.2f}, 重置"
                    )
                    self._reset_d_day()
    
    def _open_long_position(self, bar: BarData):
        """开多仓"""
        self.entry_price = bar.close_price
        self.highest_price = bar.close_price
        self.trailing_activated = False
        
        # 设置初始止损：-0.7 ATR
        self.stop_price = self.entry_price - self.d_day_atr * self.initial_stop_atr
        
        self.buy(bar.close_price, self.fixed_size)
        
        self.write_log(
            f"[开仓] 价格: {self.entry_price:.2f}, "
            f"止损: {self.stop_price:.2f} (-{self.initial_stop_atr}ATR), "
            f"止盈: {self.entry_price + self.d_day_atr * self.take_profit_atr:.2f} (+{self.take_profit_atr}ATR)"
        )
    
    def _reset_d_day(self):
        """重置D日状态"""
        self.d_day_high = 0.0
        self.d_day_close = 0.0
        self.d_day_atr = 0.0
        self.d_day_ma40 = 0.0
        self.is_d_day = False
        self.d_day_confirmed = False
    
    def _reset_position_vars(self):
        """重置持仓变量"""
        self.entry_price = 0.0
        self.stop_price = 0.0
        self.highest_price = 0.0
        self.trailing_activated = False
        self._reset_d_day()
    
    def on_order(self, order: OrderData):
        """收到订单状态更新"""
        pass
    
    def on_trade(self, trade: TradeData):
        """收到成交推送"""
        if trade.offset.value == "开":
            action = "开仓"
        else:
            action = "平仓"
            # 计算盈亏
            if self.entry_price > 0:
                pnl = (trade.price - self.entry_price) * trade.volume
                pnl_pct = (trade.price - self.entry_price) / self.entry_price * 100
                self.write_log(f"交易结束 - 盈亏: {pnl:.2f} ({pnl_pct:.2f}%)")
        
        self.write_log(
            f"[{action}] {trade.direction.value} {trade.volume}手 @ {trade.price}"
        )
        
        self.put_event()
    
    def on_stop_order(self, stop_order):
        """收到停止单推送"""
        pass
