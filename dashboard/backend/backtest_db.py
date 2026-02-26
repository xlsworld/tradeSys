"""
回测结果数据库模型
"""

from datetime import datetime
from sqlalchemy import create_engine, Column, Integer, Float, String, DateTime, Text, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from pathlib import Path
import json

Base = declarative_base()


class BacktestResult(Base):
    """回测结果表"""
    __tablename__ = 'backtest_results'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    
    # 基本信息
    strategy_name = Column(String(50), nullable=False, comment='策略名称')
    vt_symbol = Column(String(20), nullable=False, comment='合约代码')
    
    # 时间范围
    start_date = Column(String(10), comment='开始日期')
    end_date = Column(String(10), comment='结束日期')
    
    # 策略参数
    strategy_params = Column(Text, comment='策略参数JSON')
    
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
    
    # 风险指标
    max_drawdown = Column(Float, default=0)
    max_drawdown_money = Column(Float, default=0)
    sharpe_ratio = Column(Float, default=0)
    
    # 对比基准
    buy_hold_return = Column(Float, default=0)
    excess_return = Column(Float, default=0)
    
    # 详细数据（JSON格式存储）
    equity_curve = Column(Text, comment='资金曲线JSON')
    price_curve = Column(Text, comment='价格曲线JSON')
    trade_records = Column(Text, comment='交易记录JSON')
    
    # 状态
    status = Column(String(20), default='completed', comment='状态: running/completed/failed')
    
    # 时间戳
    created_at = Column(DateTime, default=datetime.now)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now)
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': self.id,
            'strategy_name': self.strategy_name,
            'vt_symbol': self.vt_symbol,
            'start_date': self.start_date,
            'end_date': self.end_date,
            'strategy_params': json.loads(self.strategy_params) if self.strategy_params else {},
            'initial_capital': self.initial_capital,
            'final_capital': self.final_capital,
            'total_return': self.total_return,
            'total_return_pct': self.total_return_pct,
            'total_trades': self.total_trades,
            'win_trades': self.win_trades,
            'loss_trades': self.loss_trades,
            'win_rate': self.win_rate,
            'max_drawdown': self.max_drawdown,
            'sharpe_ratio': self.sharpe_ratio,
            'buy_hold_return': self.buy_hold_return,
            'excess_return': self.excess_return,
            'status': self.status,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None
        }
    
    def get_equity_curve(self):
        """获取资金曲线"""
        if self.equity_curve:
            return json.loads(self.equity_curve)
        return []
    
    def get_price_curve(self):
        """获取价格曲线"""
        if self.price_curve:
            return json.loads(self.price_curve)
        return []
    
    def get_trade_records(self):
        """获取交易记录"""
        if self.trade_records:
            return json.loads(self.trade_records)
        return []


def init_backtest_database(db_path: str = None):
    """初始化回测数据库"""
    if db_path is None:
        db_path = Path(__file__).parent.parent.parent.parent / "data" / "backtest.db"
    
    db_path = Path(db_path)
    # 确保父目录存在
    db_path.parent.mkdir(parents=True, exist_ok=True)
    
    engine = create_engine(f"sqlite:///{db_path}", echo=False)
    Base.metadata.create_all(engine)
    
    return engine


class BacktestDatabase:
    """回测数据库管理类"""
    
    def __init__(self, db_path: str = None):
        if db_path is None:
            db_path = Path(__file__).parent.parent.parent.parent / "data" / "backtest.db"
        
        self.db_path = str(db_path)
        # 确保父目录存在
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        
        self.engine = create_engine(f"sqlite:///{self.db_path}", echo=False)
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        
        Base.metadata.create_all(self.engine)
    
    def get_session(self) -> Session:
        return self.SessionLocal()
    
    def save_backtest_result(self, data: dict) -> int:
        """保存回测结果，返回ID"""
        session = self.get_session()
        try:
            result = BacktestResult(
                strategy_name=data.get('strategy_name', 'Unknown'),
                vt_symbol=data.get('vt_symbol', ''),
                start_date=data.get('start_date', ''),
                end_date=data.get('end_date', ''),
                strategy_params=json.dumps(data.get('strategy_params', {})),
                initial_capital=data.get('initial_capital', 100000),
                final_capital=data.get('final_capital'),
                total_return=data.get('total_return'),
                total_return_pct=data.get('total_return_pct'),
                total_trades=data.get('total_trades', 0),
                win_trades=data.get('win_trades', 0),
                loss_trades=data.get('loss_trades', 0),
                win_rate=data.get('win_rate', 0),
                max_drawdown=data.get('max_drawdown', 0),
                sharpe_ratio=data.get('sharpe_ratio', 0),
                buy_hold_return=data.get('buy_hold_return', 0),
                excess_return=data.get('excess_return', 0),
                equity_curve=json.dumps(data.get('equity_curve', [])),
                price_curve=json.dumps(data.get('price_curve', [])),
                trade_records=json.dumps(data.get('trade_records', [])),
                status=data.get('status', 'completed')
            )
            session.add(result)
            session.commit()
            return result.id
        except Exception as e:
            session.rollback()
            print(f"保存回测结果失败: {e}")
            return None
        finally:
            session.close()
    
    def get_backtest_results(self, limit: int = 50) -> list:
        """获取回测结果列表"""
        session = self.get_session()
        try:
            results = session.query(BacktestResult).order_by(
                BacktestResult.created_at.desc()
            ).limit(limit).all()
            return [r.to_dict() for r in results]
        finally:
            session.close()
    
    def get_backtest_detail(self, result_id: int) -> BacktestResult:
        """获取回测详情"""
        session = self.get_session()
        try:
            return session.query(BacktestResult).filter(BacktestResult.id == result_id).first()
        finally:
            session.close()
    
    def delete_backtest_result(self, result_id: int) -> bool:
        """删除回测结果"""
        session = self.get_session()
        try:
            result = session.query(BacktestResult).filter(BacktestResult.id == result_id).first()
            if result:
                session.delete(result)
                session.commit()
                return True
            return False
        except Exception as e:
            session.rollback()
            print(f"删除回测结果失败: {e}")
            return False
        finally:
            session.close()


if __name__ == "__main__":
    # 测试
    db = BacktestDatabase()
    print(f"✅ 回测数据库已初始化: {db.db_path}")
    
    # 测试保存
    test_data = {
        'strategy_name': 'DualMA',
        'vt_symbol': 'RB.SHF',
        'start_date': '20250101',
        'end_date': '20260226',
        'strategy_params': {'fast': 5, 'slow': 20},
        'initial_capital': 100000,
        'final_capital': 100630,
        'total_return': 630,
        'total_return_pct': 0.63,
        'total_trades': 20,
        'win_trades': 7,
        'loss_trades': 13,
        'win_rate': 35.0,
        'buy_hold_return': -8.37,
        'excess_return': 9.0,
        'equity_curve': [{'date': '20250102', 'equity': 100000}, {'date': '20260225', 'equity': 100630}],
        'price_curve': [{'date': '20250102', 'price': 3306}, {'date': '20260225', 'price': 3076}],
        'trade_records': []
    }
    
    result_id = db.save_backtest_result(test_data)
    print(f"✅ 测试数据已保存，ID: {result_id}")
    
    # 查询
    results = db.get_backtest_results()
    print(f"✅ 查询到 {len(results)} 条记录")
    
    # 删除
    if result_id:
        db.delete_backtest_result(result_id)
        print(f"✅ 测试数据已删除")
