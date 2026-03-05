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
    FuturesMonthlyKline, SymbolInfo, MonthlyTrendCache, init_market_database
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
        查询数据缺失的时间段（优化版：基于已有数据范围判断，避免周末/节假日虚假缺口）
        
        策略：
        1. 查询该品种在数据库中已有数据的最早和最晚日期
        2. 仅对"已有范围之外"的头尾部分返回缺口
        3. 小于等于5天的缺口忽略（可能是周末/节假日/年初假期等非交易日）
        
        Returns:
            [(缺失开始日期, 缺失结束日期), ...]
        """
        from datetime import timedelta
        
        if freq not in ('daily', 'weekly'):
            return []
        
        # 获取已有数据的日期范围
        if freq == 'daily':
            existing_data = self.get_daily_kline(ts_code, start_date, end_date)
        elif freq == 'weekly':
            existing_data = self.get_weekly_kline(ts_code, start_date, end_date)
        else:
            return []
        
        if not existing_data:
            # 完全没有数据，返回整个区间作为一个缺口
            return [(start_date, end_date)]
        
        existing_dates = sorted({d.trade_date for d in existing_data})
        db_min = existing_dates[0]
        db_max = existing_dates[-1]
        
        gaps = []
        
        # 只在头部和尾部查找缺口（已覆盖范围内认为数据完整）
        if start_date < db_min:
            gap_days = (db_min - start_date).days
            # 超过5天的头部缺口才认为是真实缺失（排除元旦/春节等短假期）
            if gap_days > 5:
                gaps.append((start_date, db_min - timedelta(days=1)))
        
        if end_date > db_max:
            gap_days = (end_date - db_max).days
            # 超过5天的尾部缺口才认为是真实缺失
            if gap_days > 5:
                gaps.append((db_max + timedelta(days=1), end_date))
        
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

    # ==================== 月线趋势缓存 ====================

    def get_monthly_trend_cache(self, ts_code: str, year_months: List[str]) -> Dict[str, Dict]:
        """
        批量查询月线趋势缓存
        
        Args:
            ts_code: 品种代码
            year_months: 年月列表，如 ['2025-01', '2025-02', ...]
        
        Returns:
            {year_month: {'has_trend': bool, 'direction': str}, ...}
        """
        session = self.get_session()
        try:
            results = session.query(MonthlyTrendCache).filter(
                and_(
                    MonthlyTrendCache.ts_code == ts_code,
                    MonthlyTrendCache.year_month.in_(year_months)
                )
            ).all()
            return {
                r.year_month: {
                    'has_trend': bool(r.has_trend),
                    'direction': r.direction or 'NONE',
                }
                for r in results
            }
        finally:
            session.close()

    def save_monthly_trend_cache(self, records: List[Dict[str, Any]]) -> int:
        """
        批量保存月线趋势缓存（upsert：先查后更新/插入）

        Args:
            records: [{'ts_code': ..., 'year_month': ..., 'has_trend': 0/1, 'direction': ...}, ...]

        Returns:
            保存的记录数
        """
        session = self.get_session()
        count = 0
        try:
            for rec in records:
                existing = session.query(MonthlyTrendCache).filter(
                    and_(
                        MonthlyTrendCache.ts_code == rec['ts_code'],
                        MonthlyTrendCache.year_month == rec['year_month']
                    )
                ).first()
                if existing:
                    existing.has_trend = rec['has_trend']
                    existing.direction = rec.get('direction', 'NONE')
                else:
                    session.add(MonthlyTrendCache(**rec))
                count += 1
            session.commit()
        except Exception as e:
            session.rollback()
            print(f"保存月线趋势缓存失败: {e}")
        finally:
            session.close()
        return count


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
