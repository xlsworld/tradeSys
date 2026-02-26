"""
ATR 波动率策略

基于 ATR 指标判断波动率，在高波动时交易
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


class AtrStrategy(CtaTemplate):
    """
    ATR 波动率策略
    
    参数：
    - atr_window: ATR 计算周期
    - atr_multiplier: ATR 乘数（用于止损）
    - fixed_size: 固定交易手数
    """
    
    author = "Patrick"
    
    atr_window = 14
    atr_multiplier = 2.0
    fixed_size = 1
    
    atr_value = 0.0
    entry_price = 0.0
    stop_loss = 0.0
    
    parameters = ["atr_window", "atr_multiplier", "fixed_size"]
    variables = ["atr_value", "entry_price", "stop_loss"]
    
    def __init__(self, cta_engine, strategy_name, vt_symbol, setting):
        super().__init__(cta_engine, strategy_name, vt_symbol, setting)
        self.bg = BarGenerator(self.on_bar)
        self.am = ArrayManager()
    
    def on_init(self):
        self.write_log("ATR 策略初始化")
        self.load_bar(30)
    
    def on_start(self):
        self.write_log("策略启动")
        self.put_event()
    
    def on_stop(self):
        self.write_log("策略停止")
        self.put_event()
    
    def on_tick(self, tick: TickData):
        self.bg.update_tick(tick)
    
    def on_bar(self, bar: BarData):
        self.am.update_bar(bar)
        
        if not self.am.inited:
            return
        
        # 计算 ATR
        self.atr_value = self.am.atr(self.atr_window)
        
        # 计算均线
        sma20 = self.am.sma(20, array=False)
        sma50 = self.am.sma(50, array=False)
        
        pos = self.pos
        
        # 更新止损价格
        if pos > 0:
            self.stop_loss = max(self.stop_loss, bar.close_price - self.atr_value * self.atr_multiplier)
        elif pos < 0:
            self.stop_loss = min(self.stop_loss, bar.close_price + self.atr_value * self.atr_multiplier)
        
        # 开仓逻辑
        if pos == 0:
            # 趋势向上 + 波动适中
            if sma20 > sma50 and self.atr_value > 10:
                self.entry_price = bar.close_price
                self.stop_loss = bar.close_price - self.atr_value * self.atr_multiplier
                self.buy(bar.close_price, self.fixed_size)
            
            # 趋势向下 + 波动适中
            elif sma20 < sma50 and self.atr_value > 10:
                self.entry_price = bar.close_price
                self.stop_loss = bar.close_price + self.atr_value * self.atr_multiplier
                self.short(bar.close_price, self.fixed_size)
        
        # 止损平仓
        elif pos > 0 and bar.close_price < self.stop_loss:
            self.sell(bar.close_price, abs(pos))
        
        elif pos < 0 and bar.close_price > self.stop_loss:
            self.cover(bar.close_price, abs(pos))
        
        self.put_event()
    
    def on_order(self, order: OrderData):
        pass
    
    def on_trade(self, trade: TradeData):
        if trade.offset.value == "OPEN":
            self.entry_price = trade.price
        
        self.write_log(
            f"成交 - {trade.direction.value} {trade.offset.value} "
            f"{trade.volume}手 @ {trade.price}, ATR: {self.atr_value:.2f}"
        )
        self.put_event()
