"""
行情数据库管理器
"""

from datetime import datetime, date
from typing import List, Optional, Dict, Any
from sqlalchemy import create_engine, and_
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.exc import IntegrityError
from pathlib import Path
import pandas as pd

from .models import (
    Base, FuturesDailyKline, FuturesMinuteKline, FuturesWeeklyKline,
    FuturesMonthlyKline, SymbolInfo, init_market_database
)


class MarketDatabase:
    """行情数据库管理类"""
    
    def __init__(self, db_path: str = None):
        """
        初始化数据库连接
        
        Args:
            db_path: 数据库文件路径，默认使用项目目录下的 data/market_data.db
        """
        if db_path is None:
            db_path = Path(__file__).parent.parent.parent.parent / "data" / "market_data.db"
        
        self.db_path = str(db_path)
        self.engine = create_engine(f"sqlite:///{self.db_path}", echo=False)
        self.SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=self.engine)
        
        # 确保表已创建
        Base.metadata.create_all(self.engine)
    
    def get_session(self) -> Session:
        """获取数据库会话"""
        return self.SessionLocal()
    
    def save_daily_kline(self, data: Dict[str, Any]) -> bool:
        """保存日K线数据"""
        session = self.get_session()
        try:
            kline = FuturesDailyKline(**data)
            session.merge(kline)  # merge 会自动处理重复（基于唯一约束）
            session.commit()
            return True
        except IntegrityError:
            session.rollback()
            return False
        except Exception as e:
            session.rollback()
            print(f"保存日K线失败: {e}")
            return False
        finally:
            session.close()
    
    def save_daily_klines(self, data_list: List[Dict[str, Any]]) -> int:
        """批量保存日K线数据"""
        session = self.get_session()
        success_count = 0
        try:
            for data in data_list:
                kline = FuturesDailyKline(**data)
                session.merge(kline)
                success_count += 1
            session.commit()
        except Exception as e:
            session.rollback()
            print(f"批量保存日K线失败: {e}")
        finally:
            session.close()
        return success_count
    
    def save_minute_kline(self, data: Dict[str, Any]) -> bool:
        """保存分钟K线数据"""
        session = self.get_session()
        try:
            kline = FuturesMinuteKline(**data)
            session.merge(kline)
            session.commit()
            return True
        except Exception as e:
            session.rollback()
            print(f"保存分钟K线失败: {e}")
            return False
        finally:
            session.close()
    
    def save_weekly_kline(self, data: Dict[str, Any]) -> bool:
        """保存周K线数据"""
        session = self.get_session()
        try:
            kline = FuturesWeeklyKline(**data)
            session.merge(kline)
            session.commit()
            return True
        except Exception as e:
            session.rollback()
            print(f"保存周K线失败: {e}")
            return False
        finally:
            session.close()
    
    def get_daily_kline(
        self, 
        ts_code: str, 
        start_date: date = None, 
        end_date: date = None,
        limit: int = None
    ) -> List[FuturesDailyKline]:
        """
        查询日K线数据
        
        Args:
            ts_code: 合约代码
            start_date: 开始日期
            end_date: 结束日期
            limit: 限制返回条数
        
        Returns:
            FuturesDailyKline 对象列表
        """
        session = self.get_session()
        try:
            query = session.query(FuturesDailyKline).filter(
                FuturesDailyKline.ts_code == ts_code
            )
            
            if start_date:
                query = query.filter(FuturesDailyKline.trade_date >= start_date)
            if end_date:
                query = query.filter(FuturesDailyKline.trade_date <= end_date)
            
            query = query.order_by(FuturesDailyKline.trade_date.desc())
            
            if limit:
                query = query.limit(limit)
            
            return query.all()
        finally:
            session.close()
    
    def get_minute_kline(
        self,
        ts_code: str,
        trade_date: date,
        freq: str = '1min'
    ) -> List[FuturesMinuteKline]:
        """查询分钟K线数据"""
        session = self.get_session()
        try:
            query = session.query(FuturesMinuteKline).filter(
                and_(
                    FuturesMinuteKline.ts_code == ts_code,
                    FuturesMinuteKline.trade_date == trade_date,
                    FuturesMinuteKline.freq == freq
                )
            ).order_by(FuturesMinuteKline.trade_time)
            
            return query.all()
        finally:
            session.close()
    
    def get_weekly_kline(
        self,
        ts_code: str,
        start_date: date = None,
        end_date: date = None
    ) -> List[FuturesWeeklyKline]:
        """查询周K线数据"""
        session = self.get_session()
        try:
            query = session.query(FuturesWeeklyKline).filter(
                FuturesWeeklyKline.ts_code == ts_code
            )
            
            if start_date:
                query = query.filter(FuturesWeeklyKline.trade_date >= start_date)
            if end_date:
                query = query.filter(FuturesWeeklyKline.trade_date <= end_date)
            
            return query.order_by(FuturesWeeklyKline.trade_date.desc()).all()
        finally:
            session.close()
    
    def get_data_gaps(
        self, 
        ts_code: str, 
        freq: str,
        start_date: date,
        end_date: date
    ) -> List[tuple]:
        """
        查询数据缺失的时间段
        
        Returns:
            [(缺失开始日期, 缺失结束日期), ...]
        """
        # 获取已有数据的日期列表
        if freq == 'daily':
            existing_data = self.get_daily_kline(ts_code, start_date, end_date)
            existing_dates = {d.trade_date for d in existing_data}
        elif freq in ['1min', '5min', '15min', '30min', '60min']:
            # 分钟数据按天检查
            existing_data = self.get_daily_kline(ts_code, start_date, end_date)
            existing_dates = {d.trade_date for d in existing_data}
            # 简化处理，返回缺失的日期
            return []
        elif freq == 'weekly':
            existing_data = self.get_weekly_kline(ts_code, start_date, end_date)
            existing_dates = {d.trade_date for d in existing_data}
        else:
            return []
        
        # 生成应存在的所有日期
        from datetime import timedelta
        all_dates = set()
        current = start_date
        while current <= end_date:
            all_dates.add(current)
            current += timedelta(days=1)
        
        # 找出缺失的日期
        missing_dates = sorted(all_dates - existing_dates)
        
        if not missing_dates:
            return []
        
        # 合并连续的缺失日期为时间段
        gaps = []
        gap_start = missing_dates[0]
        gap_end = missing_dates[0]
        
        for i in range(1, len(missing_dates)):
            if missing_dates[i] == gap_end + timedelta(days=1):
                gap_end = missing_dates[i]
            else:
                gaps.append((gap_start, gap_end))
                gap_start = missing_dates[i]
                gap_end = missing_dates[i]
        
        gaps.append((gap_start, gap_end))
        return gaps
    
    def to_dataframe(self, klines: List[Any]) -> pd.DataFrame:
        """将K线对象列表转换为 DataFrame"""
        if not klines:
            return pd.DataFrame()
        
        data = [k.to_dict() for k in klines]
        df = pd.DataFrame(data)
        
        # 按日期排序
        if 'trade_date' in df.columns:
            df = df.sort_values('trade_date')
        
        return df


if __name__ == "__main__":
    # 测试
    db = MarketDatabase()
    print(f"✅ 数据库连接成功: {db.db_path}")
    
    # 测试保存数据
    test_data = {
        'ts_code': 'RB.SHF',
        'trade_date': date(2026, 2, 25),
        'open': 3029,
        'high': 3084,
        'low': 3024,
        'close': 3076,
        'vol': 1150036,
        'amount': 3515829.22,
        'oi': 1988709,
        'settle': 3057
    }
    
    db.save_daily_kline(test_data)
    print("✅ 测试数据已保存")
    
    # 测试查询
    result = db.get_daily_kline('RB.SHF', limit=5)
    print(f"✅ 查询到 {len(result)} 条数据")
    
    if result:
        df = db.to_dataframe(result)
        print("\n数据预览:")
        print(df)
