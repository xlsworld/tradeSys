"""
回测数据访问层
"""

import json
from typing import List, Optional
from sqlalchemy.orm import Session

from repositories.base_repository import BaseRepository
from models.database import BacktestResult


class BacktestRepository(BaseRepository[BacktestResult]):
    """回测结果数据访问"""
    
    def __init__(self, db: Session):
        super().__init__(db, BacktestResult)
    
    def get_results(self, limit: int = 50) -> List[BacktestResult]:
        """获取回测结果列表"""
        return self.db.query(BacktestResult).order_by(
            BacktestResult.created_at.desc()
        ).limit(limit).all()
    
    def get_by_strategy(self, strategy_name: str, limit: int = 20) -> List[BacktestResult]:
        """根据策略名称获取"""
        return self.db.query(BacktestResult).filter(
            BacktestResult.strategy_name == strategy_name
        ).order_by(BacktestResult.created_at.desc()).limit(limit).all()
    
    def save_result(self, data: dict) -> int:
        """保存回测结果"""
        result = BacktestResult(
            strategy_name=data.get('strategy_name', 'Unknown'),
            vt_symbol=data.get('vt_symbol', ''),
            start_date=data.get('start_date'),
            end_date=data.get('end_date'),
            strategy_params=data.get('strategy_params', {}),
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
        self.create(result)
        return result.id
