"""
回测业务逻辑层
"""

import json
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session

from repositories.backtest_repository import BacktestRepository
from models.database import BacktestResult


class BacktestService:
    """回测业务逻辑"""
    
    def __init__(self, db: Session):
        self.repository = BacktestRepository(db)
    
    def get_results_list(self, limit: int = 50) -> List[Dict]:
        """获取回测结果列表"""
        results = self.repository.get_results(limit)
        return [r.to_dict() for r in results]
    
    def get_result_detail(self, result_id: int) -> Optional[Dict]:
        """获取回测详情"""
        result = self.repository.get_by_id(result_id)
        if not result:
            return None
        
        detail = result.to_dict()
        detail['equity_curve'] = result.get_json_field('equity_curve')
        detail['price_curve'] = result.get_json_field('price_curve')
        detail['trade_records'] = result.get_json_field('trade_records')
        detail['trade_pairs'] = result.get_json_field('trade_pairs')
        return detail
    
    def create_backtest(self, data: dict) -> int:
        """创建回测记录"""
        return self.repository.save_result(data)
    
    def delete_backtest(self, result_id: int) -> bool:
        """删除回测记录"""
        result = self.repository.get_by_id(result_id)
        if result:
            self.repository.delete(result)
            return True
        return False
