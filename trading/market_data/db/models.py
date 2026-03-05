"""
行情数据库模型
支持期货日K、分钟K、周K、月K数据存储
"""

from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, BigInteger, Float, String, DateTime, Date, Index, UniqueConstraint
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from pathlib import Path

Base = declarative_base()


class FuturesDailyKline(Base):
    """期货日K线数据"""
    __tablename__ = 'futures_daily_kline'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    ts_code = Column(String(20), nullable=False, comment='期货合约代码，如 RB2505.SHFE')
    trade_date = Column(Date, nullable=False, comment='交易日期')
    
    # 价格数据
    open = Column(Float, nullable=False, comment='开盘价')
    high = Column(Float, nullable=False, comment='最高价')
    low = Column(Float, nullable=False, comment='最低价')
    close = Column(Float, nullable=False, comment='收盘价')
    settle = Column(Float, comment='结算价')
    pre_settle = Column(Float, comment='昨结算价')
    
    # 成交量数据
    vol = Column(BigInteger, comment='成交量（手）')
    amount = Column(Float, comment='成交金额（万元）')
    oi = Column(BigInteger, comment='持仓量（手）')
    oi_chg = Column(BigInteger, comment='持仓量变化')
    
    # 涨跌停数据
    limit_up = Column(Float, comment='涨停板价')
    limit_down = Column(Float, comment='跌停板价')
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.now, comment='创建时间')
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')
    
    # 联合唯一索引
    __table_args__ = (
        UniqueConstraint('ts_code', 'trade_date', name='uq_daily_kline'),
        Index('idx_daily_code_date', 'ts_code', 'trade_date'),
        {'comment': '期货日K线数据表'}
    )
    
    def to_dict(self):
        """转换为字典"""
        return {
            'ts_code': self.ts_code,
            'trade_date': self.trade_date.strftime('%Y%m%d') if self.trade_date else None,
            'open': self.open,
            'high': self.high,
            'low': self.low,
            'close': self.close,
            'settle': self.settle,
            'pre_settle': self.pre_settle,
            'vol': self.vol,
            'amount': self.amount,
            'oi': self.oi,
            'oi_chg': self.oi_chg,
            'limit_up': self.limit_up,
            'limit_down': self.limit_down
        }


class FuturesMinuteKline(Base):
    """期货分钟K线数据"""
    __tablename__ = 'futures_minute_kline'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    ts_code = Column(String(20), nullable=False, comment='期货合约代码')
    trade_date = Column(Date, nullable=False, comment='交易日期')
    trade_time = Column(String(10), nullable=False, comment='交易时间，如 09:30')
    freq = Column(String(10), nullable=False, default='1min', comment='分钟频率：1min/5min/15min/30min/60min')
    
    # 价格数据
    open = Column(Float, nullable=False, comment='开盘价')
    high = Column(Float, nullable=False, comment='最高价')
    low = Column(Float, nullable=False, comment='最低价')
    close = Column(Float, nullable=False, comment='收盘价')
    
    # 成交量数据
    vol = Column(BigInteger, comment='成交量（手）')
    amount = Column(Float, comment='成交金额（万元）')
    oi = Column(BigInteger, comment='持仓量（手）')
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.now)
    
    # 联合唯一索引
    __table_args__ = (
        UniqueConstraint('ts_code', 'trade_date', 'trade_time', 'freq', name='uq_minute_kline'),
        Index('idx_minute_code_datetime', 'ts_code', 'trade_date', 'trade_time'),
        Index('idx_minute_freq', 'freq'),
        {'comment': '期货分钟K线数据表'}
    )
    
    def to_dict(self):
        return {
            'ts_code': self.ts_code,
            'trade_date': self.trade_date.strftime('%Y%m%d') if self.trade_date else None,
            'trade_time': self.trade_time,
            'freq': self.freq,
            'open': self.open,
            'high': self.high,
            'low': self.low,
            'close': self.close,
            'vol': self.vol,
            'amount': self.amount,
            'oi': self.oi
        }


class FuturesWeeklyKline(Base):
    """期货周K线数据"""
    __tablename__ = 'futures_weekly_kline'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    ts_code = Column(String(20), nullable=False, comment='期货合约代码')
    trade_date = Column(Date, nullable=False, comment='交易日期（周五）')
    
    # 价格数据
    open = Column(Float, nullable=False, comment='周开盘价')
    high = Column(Float, nullable=False, comment='周最高价')
    low = Column(Float, nullable=False, comment='周最低价')
    close = Column(Float, nullable=False, comment='周收盘价')
    settle = Column(Float, comment='结算价')
    
    # 成交量数据（周累计）
    vol = Column(BigInteger, comment='周成交量（手）')
    amount = Column(Float, comment='周成交金额（万元）')
    oi = Column(BigInteger, comment='周末持仓量（手）')
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.now)
    
    __table_args__ = (
        UniqueConstraint('ts_code', 'trade_date', name='uq_weekly_kline'),
        Index('idx_weekly_code_date', 'ts_code', 'trade_date'),
        {'comment': '期货周K线数据表'}
    )
    
    def to_dict(self):
        return {
            'ts_code': self.ts_code,
            'trade_date': self.trade_date.strftime('%Y%m%d') if self.trade_date else None,
            'open': self.open,
            'high': self.high,
            'low': self.low,
            'close': self.close,
            'settle': self.settle,
            'vol': self.vol,
            'amount': self.amount,
            'oi': self.oi
        }


class FuturesMonthlyKline(Base):
    """期货月K线数据"""
    __tablename__ = 'futures_monthly_kline'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    ts_code = Column(String(20), nullable=False, comment='期货合约代码')
    trade_date = Column(Date, nullable=False, comment='交易日期（月末）')
    
    # 价格数据
    open = Column(Float, nullable=False, comment='月开盘价')
    high = Column(Float, nullable=False, comment='月最高价')
    low = Column(Float, nullable=False, comment='月最低价')
    close = Column(Float, nullable=False, comment='月收盘价')
    settle = Column(Float, comment='结算价')
    
    # 成交量数据（月累计）
    vol = Column(BigInteger, comment='月成交量（手）')
    amount = Column(Float, comment='月成交金额（万元）')
    oi = Column(BigInteger, comment='月末持仓量（手）')
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.now)
    
    __table_args__ = (
        UniqueConstraint('ts_code', 'trade_date', name='uq_monthly_kline'),
        Index('idx_monthly_code_date', 'ts_code', 'trade_date'),
        {'comment': '期货月K线数据表'}
    )
    
    def to_dict(self):
        return {
            'ts_code': self.ts_code,
            'trade_date': self.trade_date.strftime('%Y%m%d') if self.trade_date else None,
            'open': self.open,
            'high': self.high,
            'low': self.low,
            'close': self.close,
            'settle': self.settle,
            'vol': self.vol,
            'amount': self.amount,
            'oi': self.oi
        }


class SymbolInfo(Base):
    """合约基础信息表"""
    __tablename__ = 'symbol_info'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    ts_code = Column(String(20), nullable=False, unique=True, comment='合约代码')
    symbol = Column(String(10), nullable=False, comment='品种代码，如 RB')
    exchange = Column(String(10), nullable=False, comment='交易所，如 SHFE')
    name = Column(String(50), comment='合约名称')
    fut_type = Column(String(10), comment='期货类型')
    list_date = Column(Date, comment='上市日期')
    delist_date = Column(Date, comment='退市日期')
    
    # 合约规格
    contract_size = Column(Float, comment='合约乘数')
    price_tick = Column(Float, comment='最小变动价位')
    min_change = Column(Float, comment='最小变动值')
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)
    
    __table_args__ = (
        Index('idx_symbol', 'symbol'),
        Index('idx_exchange', 'exchange'),
        {'comment': '期货合约基础信息表'}
    )


class MonthlyTrendCache(Base):
    """月线趋势缓存表：记录每个品种每月的月线趋势状态"""
    __tablename__ = 'monthly_trend_cache'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    ts_code = Column(String(20), nullable=False, comment='品种代码，如 JM.DCE')
    year_month = Column(String(7), nullable=False, comment='年月，如 2025-01')
    has_trend = Column(Integer, nullable=False, default=0, comment='是否有月线趋势 0=无 1=有')
    direction = Column(String(10), comment='趋势方向 LONG/SHORT/NONE')
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.now)
    
    __table_args__ = (
        UniqueConstraint('ts_code', 'year_month', name='uq_monthly_trend'),
        Index('idx_trend_code_month', 'ts_code', 'year_month'),
        {'comment': '月线趋势缓存表'}
    )


# 频率映射表
FREQ_TABLE_MAP = {
    'daily': FuturesDailyKline,
    '1min': FuturesMinuteKline,
    '5min': FuturesMinuteKline,
    '15min': FuturesMinuteKline,
    '30min': FuturesMinuteKline,
    '60min': FuturesMinuteKline,
    'weekly': FuturesWeeklyKline,
    'monthly': FuturesMonthlyKline
}


def init_market_database(db_path: str = None):
    """初始化行情数据库"""
    if db_path is None:
        db_path = Path(__file__).parent.parent.parent / "data" / "market_data.db"
    else:
        db_path = Path(db_path)
    
    db_path.parent.mkdir(parents=True, exist_ok=True)
    
    engine = create_engine(f"sqlite:///{db_path}", echo=False)
    Base.metadata.create_all(engine)
    
    return engine


if __name__ == "__main__":
    # 测试创建数据库
    engine = init_market_database()
    print(f"✅ 行情数据库已初始化: {engine.url}")
    
    # 打印所有表
    from sqlalchemy import inspect
    inspector = inspect(engine)
    print("\n已创建表:")
    for table_name in inspector.get_table_names():
        print(f"  - {table_name}")
