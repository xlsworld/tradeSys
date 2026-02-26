"""
突破策略示例

当价格突破 N 周期高点/低点时开仓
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


class BreakoutStrategy(CtaTemplate):
    """
    突破策略
    
    参数：
    - breakout_window: 突破窗口周期
    - fixed_size: 固定交易手数
    """
    
    author = "Patrick"
    
    breakout_window = 20
    fixed_size = 1
    
    highest = 0.0
    lowest = 0.0
    
    parameters = ["breakout_window", "fixed_size"]
    variables = ["highest", "lowest"]
    
    def __init__(self, cta_engine, strategy_name, vt_symbol, setting):
        super().__init__(cta_engine, strategy_name, vt_symbol, setting)
        self.bg = BarGenerator(self.on_bar)
        self.am = ArrayManager()
    
    def on_init(self):
        self.write_log("突破策略初始化")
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
        
        # 计算突破区间
        self.highest = max(self.am.high[-self.breakout_window:])
        self.lowest = min(self.am.low[-self.breakout_window:])
        
        pos = self.pos
        
        # 向上突破开多
        if pos == 0 and bar.close_price > self.highest:
            self.buy(bar.close_price, self.fixed_size)
        
        # 向下突破开空
        elif pos == 0 and bar.close_price < self.lowest:
            self.short(bar.close_price, self.fixed_size)
        
        # 多头平仓：跌破低点
        elif pos > 0 and bar.close_price < self.lowest:
            self.sell(bar.close_price, abs(pos))
        
        # 空头平仓：突破高点
        elif pos < 0 and bar.close_price > self.highest:
            self.cover(bar.close_price, abs(pos))
        
        self.put_event()
    
    def on_order(self, order: OrderData):
        pass
    
    def on_trade(self, trade: TradeData):
        self.write_log(
            f"成交 - {trade.direction.value} {trade.offset.value} "
            f"{trade.volume}手 @ {trade.price}"
        )
        self.put_event()
