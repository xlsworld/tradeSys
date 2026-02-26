"""
数据库工具 - 用于交易引擎与 Dashboard 之间的数据同步
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from datetime import datetime
from pathlib import Path

# 数据库路径
BASE_DIR = Path(__file__).parent.parent
DB_PATH = BASE_DIR / "data" / "patrick_quant.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def save_trade(trade_data: dict):
    """保存成交记录"""
    from dashboard.backend.main import TradeRecord
    
    db = SessionLocal()
    try:
        trade = TradeRecord(
            strategy_name=trade_data.get("strategy_name"),
            vt_symbol=trade_data.get("vt_symbol"),
            trade_id=trade_data.get("trade_id"),
            order_id=trade_data.get("order_id"),
            direction=trade_data.get("direction"),
            offset=trade_data.get("offset"),
            price=trade_data.get("price"),
            volume=trade_data.get("volume"),
            trade_time=trade_data.get("trade_time", datetime.now()),
            commission=trade_data.get("commission", 0),
            pnl=trade_data.get("pnl", 0)
        )
        db.add(trade)
        db.commit()
    except Exception as e:
        db.rollback()
        print(f"保存成交记录失败: {e}")
    finally:
        db.close()


def save_order(order_data: dict):
    """保存订单记录"""
    from dashboard.backend.main import OrderRecord
    
    db = SessionLocal()
    try:
        order = OrderRecord(
            strategy_name=order_data.get("strategy_name"),
            vt_symbol=order_data.get("vt_symbol"),
            order_id=order_data.get("order_id"),
            direction=order_data.get("direction"),
            offset=order_data.get("offset"),
            price=order_data.get("price"),
            volume=order_data.get("volume"),
            status=order_data.get("status"),
            order_time=order_data.get("order_time", datetime.now())
        )
        db.add(order)
        db.commit()
    except Exception as e:
        db.rollback()
        print(f"保存订单记录失败: {e}")
    finally:
        db.close()


def update_order_status(order_id: str, status: str, traded: int = None):
    """更新订单状态"""
    from dashboard.backend.main import OrderRecord
    
    db = SessionLocal()
    try:
        order = db.query(OrderRecord).filter(OrderRecord.order_id == order_id).first()
        if order:
            order.status = status
            if traded is not None:
                order.traded = traded
            if status in ["CANCELLED", "REJECTED"]:
                order.cancel_time = datetime.now()
            db.commit()
    except Exception as e:
        db.rollback()
        print(f"更新订单状态失败: {e}")
    finally:
        db.close()
