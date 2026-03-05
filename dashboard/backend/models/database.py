"""
SQLAlchemy 数据库模型
"""

from datetime import datetime
from sqlalchemy import Column, Integer, Float, String, DateTime, Text, JSON

from core.database import Base


class TradeRecord(Base):
    """成交记录表"""
    __tablename__ = "trade_records"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    strategy_name = Column(String(50), index=True)
    vt_symbol = Column(String(20))
    trade_id = Column(String(20), unique=True)
    order_id = Column(String(20))
    direction = Column(String(10))
    offset = Column(String(10))
    price = Column(Float)
    volume = Column(Integer)
    trade_time = Column(DateTime, default=datetime.now)
    commission = Column(Float, default=0)
    pnl = Column(Float, default=0)


class OrderRecord(Base):
    """订单记录表"""
    __tablename__ = "order_records"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    strategy_name = Column(String(50), index=True)
    vt_symbol = Column(String(20))
    order_id = Column(String(20), unique=True)
    direction = Column(String(10))
    offset = Column(String(10))
    price = Column(Float)
    volume = Column(Integer)
    traded = Column(Integer, default=0)
    status = Column(String(20))
    order_time = Column(DateTime, default=datetime.now)
    cancel_time = Column(DateTime, nullable=True)


class BacktestResult(Base):
    """回测结果表"""
    __tablename__ = "backtest_results"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # 基本信息
    strategy_name = Column(String(50), nullable=False, index=True)
    vt_symbol = Column(String(20), nullable=False)
    start_date = Column(String(10))
    end_date = Column(String(10))
    
    # 策略参数
    strategy_params = Column(JSON, default=dict)
    
    # 资金表现
    initial_capital = Column(Float, default=100000)
    final_capital = Column(Float)
    total_return = Column(Float)
    total_return_pct = Column(Float)
    
    # 交易统计
    total_trades = Column(Integer, default=0)
    win_trades = Column(Integer, default=0)
    loss_trades = Column(Integer, default=0)
    win_rate = Column(Float, default=0)
    profit_loss_ratio = Column(Float, default=0)
    
    # 风险指标
    max_drawdown = Column(Float, default=0)
    sharpe_ratio = Column(Float, default=0)
    buy_hold_return = Column(Float, default=0)
    excess_return = Column(Float, default=0)
    
    # 详细数据
    equity_curve = Column(Text)  # JSON 字符串
    price_curve = Column(Text)
    trade_records = Column(Text)
    trade_pairs = Column(Text)   # 开平仓配对明细 JSON
    
    # 状态
    status = Column(String(20), default='completed')
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)
    
    def to_dict(self):
        """转换为字典"""
        import json
        return {
            'id': self.id,
            'strategy_name': self.strategy_name,
            'vt_symbol': self.vt_symbol,
            'start_date': self.start_date,
            'end_date': self.end_date,
            'strategy_params': self.strategy_params or {},
            'initial_capital': self.initial_capital,
            'final_capital': self.final_capital,
            'total_return': self.total_return,
            'total_return_pct': self.total_return_pct,
            'total_trades': self.total_trades,
            'win_trades': self.win_trades,
            'loss_trades': self.loss_trades,
            'win_rate': self.win_rate,
            'profit_loss_ratio': self.profit_loss_ratio,
            'max_drawdown': self.max_drawdown,
            'sharpe_ratio': self.sharpe_ratio,
            'buy_hold_return': self.buy_hold_return,
            'excess_return': self.excess_return,
            'status': self.status,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None
        }
    
    def get_json_field(self, field_name):
        """获取 JSON 字段"""
        import json
        field = getattr(self, field_name)
        if field:
            try:
                return json.loads(field)
            except:
                return []
        return []


class MarketData(Base):
    """行情数据表"""
    __tablename__ = "market_data"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    ts_code = Column(String(20), index=True)
    trade_date = Column(String(10))
    open = Column(Float)
    high = Column(Float)
    low = Column(Float)
    close = Column(Float)
    vol = Column(Integer)
    amount = Column(Float)
    oi = Column(Integer)
    created_at = Column(DateTime, default=datetime.now)
