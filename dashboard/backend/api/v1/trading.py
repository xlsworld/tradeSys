"""
交易数据 API 路由
提供前端 dashboard 需要的实时数据接口
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from datetime import datetime, timedelta

from core.database import get_db
from models.database import TradeRecord, OrderRecord, BacktestResult
from models.schemas import ResponseModel

router = APIRouter(tags=["交易数据"])


@router.get("/pnl/summary", response_model=ResponseModel)
async def get_pnl_summary(db: Session = Depends(get_db)):
    """获取盈亏汇总数据"""
    # 从回测结果中获取汇总数据
    latest_result = db.query(BacktestResult).order_by(desc(BacktestResult.created_at)).first()
    
    if not latest_result:
        return ResponseModel(data={
            "total_pnl": 0,
            "win_rate": 0,
            "total_trades": 0,
            "sharpe_ratio": 0,
            "strategies": []
        })
    
    summary = {
        "total_pnl": latest_result.total_return or 0,
        "win_rate": latest_result.win_rate or 0,
        "total_trades": latest_result.total_trades or 0,
        "sharpe_ratio": latest_result.sharpe_ratio or 0,
        "strategies": [{
            "name": latest_result.strategy_name,
            "symbol": latest_result.vt_symbol,
            "total_pnl": latest_result.total_return or 0,
            "win_rate": latest_result.win_rate or 0,
            "total_trades": latest_result.total_trades or 0
        }] if latest_result else []
    }
    
    return ResponseModel(data=summary)


@router.get("/trades", response_model=ResponseModel)
async def get_trades(
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db)
):
    """获取成交记录列表"""
    trades = db.query(TradeRecord).order_by(desc(TradeRecord.trade_time)).limit(limit).all()
    
    result = []
    for trade in trades:
        result.append({
            "id": trade.id,
            "trade_id": trade.trade_id,
            "vt_symbol": trade.vt_symbol,
            "direction": trade.direction,
            "offset": trade.offset,
            "price": trade.price,
            "volume": trade.volume,
            "trade_time": trade.trade_time.isoformat() if trade.trade_time else None,
            "pnl": trade.pnl,
            "commission": trade.commission
        })
    
    return ResponseModel(data=result)


@router.get("/positions", response_model=ResponseModel)
async def get_positions(db: Session = Depends(get_db)):
    """获取当前持仓（基于成交记录计算）"""
    # 计算每个合约的净持仓
    trades = db.query(TradeRecord).all()
    
    positions = {}
    for trade in trades:
        symbol = trade.vt_symbol
        if symbol not in positions:
            positions[symbol] = {"vt_symbol": symbol, "volume": 0, "avg_price": 0, "pnl": 0}
        
        volume = trade.volume if trade.direction == "LONG" else -trade.volume
        positions[symbol]["volume"] += volume
    
    # 过滤掉空仓位的
    active_positions = [p for p in positions.values() if p["volume"] != 0]
    
    return ResponseModel(data={"positions": active_positions})


@router.get("/pnl/equity", response_model=ResponseModel)
async def get_equity_curve(db: Session = Depends(get_db)):
    """获取权益曲线数据"""
    latest_result = db.query(BacktestResult).order_by(desc(BacktestResult.created_at)).first()
    
    if not latest_result or not latest_result.equity_curve:
        return ResponseModel(data=[])
    
    # 解析权益曲线数据
    equity_data = latest_result.equity_curve
    if isinstance(equity_data, str):
        import json
        try:
            equity_data = json.loads(equity_data)
        except:
            equity_data = []
    
    formatted_data = []
    for i, point in enumerate(equity_data):
        formatted_data.append({
            "index": i,
            "equity": point if isinstance(point, (int, float)) else point.get("equity", 0),
            "date": point.get("date", "") if isinstance(point, dict) else ""
        })
    
    return ResponseModel(data=formatted_data)


@router.get("/pnl/daily", response_model=ResponseModel)
async def get_daily_pnl(
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db)
):
    """获取每日盈亏数据"""
    # 获取最近的成交记录并按日期分组
    since_date = datetime.now() - timedelta(days=days)
    
    trades = db.query(TradeRecord).filter(
        TradeRecord.trade_time >= since_date
    ).order_by(TradeRecord.trade_time).all()
    
    # 按日期分组计算盈亏
    daily_pnl = {}
    for trade in trades:
        date_str = trade.trade_time.strftime("%Y-%m-%d") if trade.trade_time else "Unknown"
        if date_str not in daily_pnl:
            daily_pnl[date_str] = 0
        daily_pnl[date_str] += (trade.pnl or 0) - (trade.commission or 0)
    
    # 格式化结果
    result = [{"date": date, "pnl": pnl} for date, pnl in sorted(daily_pnl.items())]
    
    # 如果没有数据，返回空数组
    if not result:
        result = []
    
    return ResponseModel(data=result)


@router.get("/orders", response_model=ResponseModel)
async def get_orders(
    limit: int = Query(20, ge=1, le=100),
    status: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """获取订单列表"""
    query = db.query(OrderRecord).order_by(desc(OrderRecord.order_time))
    
    if status:
        query = query.filter(OrderRecord.status == status)
    
    orders = query.limit(limit).all()
    
    result = []
    for order in orders:
        result.append({
            "id": order.id,
            "order_id": order.order_id,
            "vt_symbol": order.vt_symbol,
            "direction": order.direction,
            "offset": order.offset,
            "price": order.price,
            "volume": order.volume,
            "traded": order.traded,
            "status": order.status,
            "order_time": order.order_time.isoformat() if order.order_time else None
        })
    
    return ResponseModel(data=result)
