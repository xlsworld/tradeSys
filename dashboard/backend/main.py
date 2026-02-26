"""
Dashboard 后端 - FastAPI
提供 RESTful API 供前端查询交易数据
"""

from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import create_engine, Column, Integer, Float, String, DateTime, Text, Date
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from datetime import datetime, timedelta, date as dt_date
from typing import List, Optional
from pydantic import BaseModel
import json
from pathlib import Path

# 导入回测数据库
from backtest_db import BacktestDatabase, init_backtest_database

# ============ 回测数据库实例 ============
backtest_db = BacktestDatabase()

# ============ 数据库模型 ============
Base = declarative_base()

class TradeRecord(Base):
    """成交记录表"""
    __tablename__ = "trades"
    
    id = Column(Integer, primary_key=True, index=True)
    strategy_name = Column(String(50), index=True)
    vt_symbol = Column(String(20))
    trade_id = Column(String(20), unique=True)
    order_id = Column(String(20))
    direction = Column(String(10))
    offset = Column(String(10))
    price = Column(Float)
    volume = Column(Integer)
    trade_time = Column(DateTime)
    commission = Column(Float, default=0)
    pnl = Column(Float, default=0)


class OrderRecord(Base):
    """订单记录表"""
    __tablename__ = "orders"
    
    id = Column(Integer, primary_key=True, index=True)
    strategy_name = Column(String(50), index=True)
    vt_symbol = Column(String(20))
    order_id = Column(String(20), unique=True)
    direction = Column(String(10))
    offset = Column(String(10))
    price = Column(Float)
    volume = Column(Integer)
    traded = Column(Integer, default=0)
    status = Column(String(20))
    order_time = Column(DateTime)
    cancel_time = Column(DateTime, nullable=True)


class DailyPnl(Base):
    """每日盈亏统计"""
    __tablename__ = "daily_pnl"
    
    id = Column(Integer, primary_key=True, index=True)
    strategy_name = Column(String(50), index=True)
    date = Column(Date, index=True)
    start_balance = Column(Float)
    end_balance = Column(Float)
    total_pnl = Column(Float)
    commission = Column(Float)
    slippage = Column(Float)
    trade_count = Column(Integer)
    win_count = Column(Integer)
    loss_count = Column(Integer)


# ============ Pydantic 模型 ============
class TradeResponse(BaseModel):
    id: int
    strategy_name: str
    vt_symbol: str
    direction: str
    offset: str
    price: float
    volume: int
    trade_time: datetime
    pnl: float
    
    class Config:
        from_attributes = True


class OrderResponse(BaseModel):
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


class Position(BaseModel):
    vt_symbol: str
    direction: str
    volume: int
    open_price: float
    current_price: float
    unrealized_pnl: float


# ============ 数据库初始化 ============
BASE_DIR = Path(__file__).parent.parent.parent
DB_PATH = BASE_DIR / "data" / "patrick_quant.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# 创建表
Base.metadata.create_all(bind=engine)

# 依赖函数
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ============ FastAPI 应用 ============
app = FastAPI(title="PatrickQuant Dashboard API", version="1.0.0")

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============ API 路由 ============

@app.get("/")
def root():
    return {"message": "PatrickQuant Dashboard API", "version": "1.0.0"}


@app.get("/api/trades")
def get_trades(
    strategy: Optional[str] = None,
    symbol: Optional[str] = None,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """获取成交记录"""
    query = db.query(TradeRecord)
    
    if strategy:
        query = query.filter(TradeRecord.strategy_name == strategy)
    if symbol:
        query = query.filter(TradeRecord.vt_symbol == symbol)
    
    trades = query.order_by(TradeRecord.trade_time.desc()).limit(limit).all()
    return trades


@app.get("/api/orders")
def get_orders(
    strategy: Optional[str] = None,
    status: Optional[str] = None,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """获取订单记录"""
    query = db.query(OrderRecord)
    
    if strategy:
        query = query.filter(OrderRecord.strategy_name == strategy)
    if status:
        query = query.filter(OrderRecord.status == status)
    
    orders = query.order_by(OrderRecord.order_time.desc()).limit(limit).all()
    return orders


@app.get("/api/pnl/summary")
def get_pnl_summary(db: Session = Depends(get_db)):
    """获取盈亏汇总统计"""
    # 示例返回（实际应从数据库计算）
    return {
        "strategies": [
            {
                "strategy_name": "DualMA_Strategy",
                "total_trades": 156,
                "win_trades": 78,
                "loss_trades": 78,
                "win_rate": 0.5,
                "total_pnl": 12500.0,
                "avg_pnl_per_trade": 80.13,
                "max_drawdown": -3200.0,
                "sharpe_ratio": 1.25
            }
        ]
    }


@app.get("/api/pnl/daily")
def get_daily_pnl(
    strategy: Optional[str] = None,
    days: int = 30,
    db: Session = Depends(get_db)
):
    """获取每日盈亏数据（用于图表）"""
    today = datetime.now().date()
    data = []
    
    for i in range(days):
        date = today - timedelta(days=i)
        data.append({
            "date": date.strftime("%Y-%m-%d"),
            "pnl": 100 + i * 10 + (i % 3 - 1) * 50
        })
    
    return {"data": list(reversed(data))}


@app.get("/api/pnl/equity")
def get_equity_curve(
    strategy: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """获取权益曲线数据"""
    data = []
    equity = 100000
    
    for i in range(100):
        equity += (i % 5 - 2) * 100
        data.append({
            "index": i,
            "equity": equity
        })
    
    return {"data": data}


@app.get("/api/positions")
def get_positions(db: Session = Depends(get_db)):
    """获取当前持仓"""
    return {
        "positions": [
            {
                "vt_symbol": "rb2505.SHFE",
                "direction": "LONG",
                "volume": 2,
                "open_price": 3500.0,
                "current_price": 3520.0,
                "unrealized_pnl": 400.0
            }
        ]
    }


@app.post("/api/notify/test")
def test_notification(message: str = "测试消息"):
    """测试通知功能"""
    import sys
    sys.path.insert(0, str(BASE_DIR))
    from utils.notification import notifier
    
    notifier.info("测试通知", message)
    return {"status": "ok", "message": "通知已发送"}


# ============ 回测结果 API ============

@app.get("/api/backtest/results")
def get_backtest_results(limit: int = 50):
    """获取回测结果列表"""
    results = backtest_db.get_backtest_results(limit=limit)
    return {"results": results}


@app.get("/api/backtest/detail/{result_id}")
def get_backtest_detail(result_id: int):
    """获取回测详情"""
    result = backtest_db.get_backtest_detail(result_id)
    if not result:
        raise HTTPException(status_code=404, detail="回测结果不存在")
    
    return {
        "basic": result.to_dict(),
        "equity_curve": result.get_equity_curve(),
        "price_curve": result.get_price_curve(),
        "trade_records": result.get_trade_records()
    }


@app.get("/api/backtest/equity/{result_id}")
def get_backtest_equity(result_id: int):
    """获取回测资金曲线"""
    result = backtest_db.get_backtest_detail(result_id)
    if not result:
        raise HTTPException(status_code=404, detail="回测结果不存在")
    
    return {"data": result.get_equity_curve()}


@app.get("/api/backtest/price/{result_id}")
def get_backtest_price(result_id: int):
    """获取回测价格曲线"""
    result = backtest_db.get_backtest_detail(result_id)
    if not result:
        raise HTTPException(status_code=404, detail="回测结果不存在")
    
    return {"data": result.get_price_curve()}


@app.delete("/api/backtest/delete/{result_id}")
def delete_backtest_result(result_id: int):
    """删除回测结果"""
    success = backtest_db.delete_backtest_result(result_id)
    if success:
        return {"status": "ok", "message": "删除成功"}
    else:
        raise HTTPException(status_code=404, detail="回测结果不存在或删除失败")


@app.post("/api/backtest/save")
def save_backtest_result(data: dict):
    """保存回测结果"""
    result_id = backtest_db.save_backtest_result(data)
    if result_id:
        return {"status": "ok", "id": result_id, "message": "保存成功"}
    else:
        raise HTTPException(status_code=500, detail="保存失败")


if __name__ == "__main__":
    import uvicorn
    print("🚀 启动 PatrickQuant Dashboard API")
    print("📡 访问: http://localhost:8000")
    print("📖 API文档: http://localhost:8000/docs")
    uvicorn.run(app, host="0.0.0.0", port=8000)
