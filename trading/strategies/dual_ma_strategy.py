# vn.py CTA 策略模板

from vnpy_ctastrategy import (
    CtaTemplate,
    StopOrder,
    TickData,
    BarData,
    TradeData,
    OrderData,
    BarGenerator,
    ArrayManager,
)


class DualMaStrategy(CtaTemplate):
    """
    双均线策略 - 经典入门策略
    
    策略逻辑：
    - 快线（如5周期）上穿慢线（如20周期）→ 做多
    - 快线下穿慢线 → 做空
    - 固定手数交易
    
    参数说明：
    - fast_window: 快线周期
    - slow_window: 慢线周期
    - fixed_size: 每次交易手数
    """
    
    author = "Patrick"
    
    # 策略参数
    fast_window = 5
    slow_window = 20
    fixed_size = 1
    
    # 策略变量
    fast_ma = 0.0
    slow_ma = 0.0
    
    parameters = ["fast_window", "slow_window", "fixed_size"]
    variables = ["fast_ma", "slow_ma"]
    
    def __init__(self, cta_engine, strategy_name, vt_symbol, setting):
        """"""
        super().__init__(cta_engine, strategy_name, vt_symbol, setting)
        
        self.bg = BarGenerator(self.on_bar)
        self.am = ArrayManager()
    
    def on_init(self):
        """
        策略初始化时调用
        """
        self.write_log("策略初始化")
        self.load_bar(10)  # 加载10天历史数据
    
    def on_start(self):
        """
        策略启动时调用
        """
        self.write_log("策略启动")
        self.put_event()
    
    def on_stop(self):
        """
        策略停止时调用
        """
        self.write_log("策略停止")
        self.put_event()
    
    def on_tick(self, tick: TickData):
        """
        收到行情 tick 推送
        """
        self.bg.update_tick(tick)
    
    def on_bar(self, bar: BarData):
        """
        收到 K 线 bar 推送
        核心交易逻辑在这里
        """
        # 更新 K 线到 array manager
        self.am.update_bar(bar)
        
        # 等待足够数据
        if not self.am.inited:
            return
        
        # 计算双均线
        self.fast_ma = self.am.sma(self.fast_window, array=False)
        self.slow_ma = self.am.sma(self.slow_window, array=False)
        
        # 获取持仓
        pos = self.pos
        
        # 交易信号判断
        if self.fast_ma > self.slow_ma:
            # 多头信号
            if pos <= 0:
                # 平空仓，开多仓
                if pos < 0:
                    self.cover(bar.close_price, abs(pos))
                self.buy(bar.close_price, self.fixed_size)
        
        elif self.fast_ma < self.slow_ma:
            # 空头信号
            if pos >= 0:
                # 平多仓，开空仓
                if pos > 0:
                    self.sell(bar.close_price, abs(pos))
                self.short(bar.close_price, self.fixed_size)
        
        # 更新 UI
        self.put_event()
    
    def on_order(self, order: OrderData):
        """
        收到订单状态更新
        """
        pass
    
    def on_trade(self, trade: TradeData):
        """
        收到成交推送
        """
        # 记录交易日志
        self.write_log(
            f"成交 - {trade.direction.value} {trade.offset.value} "
            f"{trade.volume}手 @ {trade.price}"
        )
        
        # 发送交易通知到 dashboard
        self.send_trade_to_dashboard(trade)
        
        self.put_event()
    
    def on_stop_order(self, stop_order: StopOrder):
        """
        收到停止单推送
        """
        pass
    
    def send_trade_to_dashboard(self, trade: TradeData):
        """
        发送成交信息到 dashboard（可扩展）
        """
        # 这里可以通过消息队列或 HTTP 发送到 dashboard
        pass
