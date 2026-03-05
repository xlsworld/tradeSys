"""
Pydantic 数据模型 (Schemas)
用于 API 请求/响应验证
"""

from datetime import datetime, date
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


# ============ 通用响应模型 ============

class ResponseModel(BaseModel):
    """通用响应"""
    code: int = 200
    message: str = "success"
    data: Optional[Any] = None


class PaginationModel(BaseModel):
    """分页信息"""
    total: int
    page: int
    page_size: int
    pages: int


class PaginatedResponse(ResponseModel):
    """分页响应"""
    data: List[Any]
    pagination: PaginationModel


# ============ 交易相关模型 ============

class TradeRecordSchema(BaseModel):
    """成交记录"""
    id: int
    strategy_name: str
    vt_symbol: str
    direction: str
    offset: str
    price: float
    volume: int
    trade_time: datetime
    pnl: Optional[float] = 0
    
    class Config:
        from_attributes = True


class OrderRecordSchema(BaseModel):
    """订单记录"""
    id: int
    strategy_name: str
    vt_symbol: str
    direction: str
    offset: str
    price: float
    volume: int
    traded: int
    status: str
    order_time: datetime
    
    class Config:
        from_attributes = True


class PositionSchema(BaseModel):
    """持仓信息"""
    vt_symbol: str
    direction: str
    volume: int
    open_price: float
    current_price: float
    unrealized_pnl: float


# ============ 回测相关模型 ============

class BacktestCreateSchema(BaseModel):
    """创建回测请求"""
    strategy_name: str
    vt_symbol: str
    start_date: str
    end_date: str
    strategy_params: Dict[str, Any] = Field(default_factory=dict)
    initial_capital: float = 100000


class BacktestResponseSchema(BaseModel):
    """回测结果响应"""
    id: int
    strategy_name: str
    vt_symbol: str
    start_date: str
    end_date: str
    strategy_params: Dict[str, Any]
    initial_capital: float
    final_capital: float
    total_return: float
    total_return_pct: float
    total_trades: int
    win_trades: int
    loss_trades: int
    win_rate: float
    profit_loss_ratio: float = 0
    max_drawdown: float
    sharpe_ratio: float
    buy_hold_return: float
    excess_return: float
    status: str
    created_at: str
    
    class Config:
        from_attributes = True


class BacktestDetailSchema(BacktestResponseSchema):
    """回测详情（含曲线数据）"""
    equity_curve: List[Dict[str, Any]]
    price_curve: List[Dict[str, Any]]
    trade_records: List[Dict[str, Any]]


# ============ 行情相关模型 ============

class MarketDataSchema(BaseModel):
    """行情数据"""
    ts_code: str
    trade_date: str
    open: float
    high: float
    low: float
    close: float
    vol: Optional[int] = None
    amount: Optional[float] = None
    oi: Optional[int] = None


class KlineRequestSchema(BaseModel):
    """K线数据请求"""
    ts_code: str
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    limit: Optional[int] = 100
