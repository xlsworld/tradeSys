"""
行情数据管理器
核心功能：
1. 优先从本地数据库查询
2. 本地没有则从接口获取
3. 获取后写入本地数据库缓存
4. 支持日K、分钟K、周K、月K
"""

from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional, Union
import pandas as pd

from ..db.database import MarketDatabase
from ..db.models import FuturesDailyKline, FuturesMinuteKline, FuturesWeeklyKline, FuturesMonthlyKline
from ..connectors.tushare_connector import create_connector, DataSourceConnector


class MarketDataManager:
    """
    行情数据管理器
    
    使用示例:
        md = MarketDataManager()
        
        # 获取日K数据（自动缓存）
        df = md.get_daily_kline('RB.SHF', start_date='20240101', end_date='20241231')
        
        # 获取最近5天数据
        df = md.get_daily_kline('RB.SHF', limit=5)
        
        # 获取分钟数据
        df = md.get_minute_kline('RB.SHF', trade_date='20240225', freq='5min')
    """
    
    def __init__(
        self, 
        db_path: str = None,
        connector_source: str = "tinyshare",
        connector_kwargs: Dict = None
    ):
        """
        初始化行情管理器
        
        Args:
            db_path: 数据库路径
            connector_source: 数据源类型，默认 tinyshare
            connector_kwargs: 数据源连接器参数
        """
        # 初始化数据库
        self.db = MarketDatabase(db_path)
        
        # 初始化数据源连接器
        if connector_kwargs is None:
            connector_kwargs = {}
        self.connector = create_connector(connector_source, **connector_kwargs)
        
        print(f"✅ 行情管理器初始化完成")
        print(f"   数据库: {self.db.db_path}")
        print(f"   数据源: {connector_source}")
    
    def get_daily_kline(
        self, 
        ts_code: str, 
        start_date: Union[str, date] = None, 
        end_date: Union[str, date] = None,
        limit: int = None,
        auto_fill: bool = True
    ) -> pd.DataFrame:
        """
        获取期货日K线数据
        
        逻辑：
        1. 先查询本地数据库
        2. 如果有缺失且 auto_fill=True，则从接口获取补充
        3. 将新数据写入本地缓存
        
        Args:
            ts_code: 合约代码，如 'RB.SHF'
            start_date: 开始日期（YYYYMMDD 或 date 对象）
            end_date: 结束日期（YYYYMMDD 或 date 对象）
            limit: 限制返回条数（从最新日期往前数）
            auto_fill: 是否自动从接口补充缺失数据
        
        Returns:
            DataFrame 包含日K数据
        """
        # 标准化日期格式
        start_date = self._normalize_date(start_date)
        end_date = self._normalize_date(end_date)
        
        # 如果设置了 limit，计算 start_date
        if limit:
            if not end_date:
                end_date = date.today()
            if not start_date:
                start_date = end_date - timedelta(days=limit * 2)  # 多取一些以防节假日
        
        # 1. 查询本地数据库
        db_data = self.db.get_daily_kline(ts_code, start_date, end_date)
        
        # 2. 检查是否需要补充数据
        if auto_fill and start_date and end_date:
            gaps = self.db.get_data_gaps(ts_code, 'daily', start_date, end_date)
            
            if gaps:
                print(f"发现 {len(gaps)} 个数据缺口，从接口补充...")
                for gap_start, gap_end in gaps:
                    # 从接口获取缺失数据
                    gap_df = self._fetch_daily_from_source(
                        ts_code, 
                        gap_start.strftime('%Y%m%d'),
                        gap_end.strftime('%Y%m%d')
                    )
                    
                    if not gap_df.empty:
                        # 写入数据库
                        self._save_daily_to_db(ts_code, gap_df)
                        print(f"   补充 {len(gap_df)} 条数据 [{gap_start} ~ {gap_end}]")
                
                # 重新查询数据库
                db_data = self.db.get_daily_kline(ts_code, start_date, end_date)
        
        # 3. 如果没有本地数据且允许自动填充，从接口获取
        if not db_data and auto_fill:
            print(f"本地无数据，从接口获取 [{ts_code}]...")
            source_df = self._fetch_daily_from_source(
                ts_code,
                start_date.strftime('%Y%m%d') if start_date else None,
                end_date.strftime('%Y%m%d') if end_date else None
            )
            
            if not source_df.empty:
                # 写入数据库
                self._save_daily_to_db(ts_code, source_df)
                # 重新查询
                db_data = self.db.get_daily_kline(ts_code, start_date, end_date)
        
        # 4. 转换为 DataFrame
        df = self.db.to_dataframe(db_data)
        
        # 5. 应用 limit
        if limit and not df.empty:
            df = df.tail(limit)
        
        return df
    
    def get_minute_kline(
        self,
        ts_code: str,
        trade_date: Union[str, date],
        freq: str = '1min',
        auto_fill: bool = True
    ) -> pd.DataFrame:
        """
        获取期货分钟K线数据
        
        Args:
            ts_code: 合约代码
            trade_date: 交易日期
            freq: 分钟频率 1min/5min/15min/30min/60min
            auto_fill: 是否自动补充数据
        
        Returns:
            DataFrame 包含分钟K数据
        """
        trade_date = self._normalize_date(trade_date)
        
        # 查询本地数据库
        db_data = self.db.get_minute_kline(ts_code, trade_date, freq)
        
        # 如果没有数据且允许自动填充
        if not db_data and auto_fill:
            print(f"本地无分钟数据，从接口获取 [{ts_code} {trade_date}]...")
            # 从接口获取
            source_df = self.connector.get_minute_kline(
                ts_code,
                trade_date.strftime('%Y%m%d'),
                freq
            )
            
            if not source_df.empty:
                # 写入数据库
                self._save_minute_to_db(ts_code, trade_date, freq, source_df)
                # 重新查询
                db_data = self.db.get_minute_kline(ts_code, trade_date, freq)
        
        return self.db.to_dataframe(db_data)
    
    def get_weekly_kline(
        self,
        ts_code: str,
        start_date: Union[str, date] = None,
        end_date: Union[str, date] = None,
        auto_fill: bool = True
    ) -> pd.DataFrame:
        """
        获取期货周K线数据
        
        Args:
            ts_code: 合约代码
            start_date: 开始日期
            end_date: 结束日期
            auto_fill: 是否自动补充数据
        
        Returns:
            DataFrame 包含周K数据
        """
        start_date = self._normalize_date(start_date) if start_date else None
        end_date = self._normalize_date(end_date) if end_date else None
        
        # 查询本地数据库
        db_data = self.db.get_weekly_kline(ts_code, start_date, end_date)
        
        # 如果没有数据且允许自动填充，从日K聚合生成
        if not db_data and auto_fill:
            print(f"本地无周K数据，从日K聚合生成 [{ts_code}]...")
            
            # 获取日K数据
            daily_df = self.get_daily_kline(
                ts_code,
                start_date - timedelta(days=7) if start_date else None,
                end_date,
                auto_fill=True
            )
            
            if not daily_df.empty:
                # 聚合为周K
                weekly_df = self._aggregate_to_weekly(daily_df)
                # 写入数据库
                self._save_weekly_to_db(ts_code, weekly_df)
                # 重新查询
                db_data = self.db.get_weekly_kline(ts_code, start_date, end_date)
        
        return self.db.to_dataframe(db_data)
    
    def get_main_contract(self, symbol: str = "RB") -> Optional[str]:
        """获取主力合约代码"""
        return self.connector.get_main_contract(symbol)
    
    def refresh_data(self, ts_code: str, freq: str = 'daily') -> int:
        """
        刷新数据（强制从接口获取最新数据）
        
        Args:
            ts_code: 合约代码
            freq: 数据频率
        
        Returns:
            更新的数据条数
        """
        if freq == 'daily':
            # 获取最近30天数据
            end_date = datetime.now().strftime('%Y%m%d')
            start_date = (datetime.now() - timedelta(days=30)).strftime('%Y%m%d')
            
            df = self._fetch_daily_from_source(ts_code, start_date, end_date)
            if not df.empty:
                return self._save_daily_to_db(ts_code, df)
        
        return 0
    
    def _normalize_date(self, date_input: Union[str, date, None]) -> Optional[date]:
        """标准化日期格式"""
        if date_input is None:
            return None
        
        if isinstance(date_input, date):
            return date_input
        
        if isinstance(date_input, str):
            # 尝试解析 YYYYMMDD 格式
            try:
                return datetime.strptime(date_input, "%Y%m%d").date()
            except ValueError:
                # 尝试其他格式
                try:
                    return pd.to_datetime(date_input).date()
                except:
                    raise ValueError(f"无法解析日期格式: {date_input}")
        
        raise ValueError(f"不支持的日期类型: {type(date_input)}")
    
    def _fetch_daily_from_source(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
        """从数据源获取日K数据"""
        return self.connector.get_daily_kline(ts_code, start_date, end_date)
    
    def _save_daily_to_db(self, ts_code: str, df: pd.DataFrame) -> int:
        """保存日K数据到数据库"""
        if df.empty:
            return 0
        
        records = []
        for _, row in df.iterrows():
            record = {
                'ts_code': ts_code,
                'trade_date': row['trade_date'] if isinstance(row['trade_date'], date) else pd.to_datetime(row['trade_date']).date(),
                'open': float(row['open']),
                'high': float(row['high']),
                'low': float(row['low']),
                'close': float(row['close']),
                'vol': int(row['vol']) if pd.notna(row['vol']) else 0,
                'amount': float(row['amount']) if pd.notna(row['amount']) else 0,
                'oi': int(row['oi']) if pd.notna(row['oi']) else 0,
            }
            
            # 可选字段
            if 'settle' in row and pd.notna(row['settle']):
                record['settle'] = float(row['settle'])
            if 'pre_settle' in row and pd.notna(row['pre_settle']):
                record['pre_settle'] = float(row['pre_settle'])
            if 'oi_chg' in row and pd.notna(row['oi_chg']):
                record['oi_chg'] = int(row['oi_chg'])
            if 'limit_up' in row and pd.notna(row['limit_up']):
                record['limit_up'] = float(row['limit_up'])
            if 'limit_down' in row and pd.notna(row['limit_down']):
                record['limit_down'] = float(row['limit_down'])
            
            records.append(record)
        
        return self.db.save_daily_klines(records)
    
    def _save_minute_to_db(self, ts_code: str, trade_date: date, freq: str, df: pd.DataFrame) -> int:
        """保存分钟K数据到数据库"""
        if df.empty:
            return 0
        
        count = 0
        for _, row in df.iterrows():
            record = {
                'ts_code': ts_code,
                'trade_date': trade_date,
                'trade_time': row.get('trade_time', ''),
                'freq': freq,
                'open': float(row['open']),
                'high': float(row['high']),
                'low': float(row['low']),
                'close': float(row['close']),
                'vol': int(row['vol']) if pd.notna(row.get('vol')) else 0,
                'amount': float(row['amount']) if pd.notna(row.get('amount')) else 0,
                'oi': int(row['oi']) if pd.notna(row.get('oi')) else 0,
            }
            
            if self.db.save_minute_kline(record):
                count += 1
        
        return count
    
    def _save_weekly_to_db(self, ts_code: str, df: pd.DataFrame) -> int:
        """保存周K数据到数据库"""
        if df.empty:
            return 0
        
        count = 0
        for _, row in df.iterrows():
            record = {
                'ts_code': ts_code,
                'trade_date': row['trade_date'] if isinstance(row['trade_date'], date) else pd.to_datetime(row['trade_date']).date(),
                'open': float(row['open']),
                'high': float(row['high']),
                'low': float(row['low']),
                'close': float(row['close']),
                'vol': int(row['vol']),
                'amount': float(row['amount']),
                'oi': int(row['oi']),
            }
            if 'settle' in row:
                record['settle'] = float(row['settle'])
            
            if self.db.save_weekly_kline(record):
                count += 1
        
        return count
    
    def _aggregate_to_weekly(self, daily_df: pd.DataFrame) -> pd.DataFrame:
        """将日K数据聚合为周K"""
        if daily_df.empty:
            return pd.DataFrame()
        
        df = daily_df.copy()
        df['trade_date'] = pd.to_datetime(df['trade_date'])
        df.set_index('trade_date', inplace=True)
        
        weekly_df = pd.DataFrame()
        weekly_df['open'] = df['open'].resample('W-FRI').first()
        weekly_df['high'] = df['high'].resample('W-FRI').max()
        weekly_df['low'] = df['low'].resample('W-FRI').min()
        weekly_df['close'] = df['close'].resample('W-FRI').last()
        weekly_df['vol'] = df['vol'].resample('W-FRI').sum()
        weekly_df['amount'] = df['amount'].resample('W-FRI').sum()
        weekly_df['oi'] = df['oi'].resample('W-FRI').last()
        
        if 'settle' in df.columns:
            weekly_df['settle'] = df['settle'].resample('W-FRI').last()
        
        weekly_df = weekly_df.dropna()
        weekly_df.reset_index(inplace=True)
        weekly_df['trade_date'] = weekly_df['trade_date'].dt.date
        
        return weekly_df


if __name__ == "__main__":
    # 测试行情管理器
    print("=" * 60)
    print("测试行情数据管理器")
    print("=" * 60)
    
    md = MarketDataManager()
    
    # 测试1：获取日K数据（自动缓存）
    print("\n【测试1】获取螺纹钢最近5天日K数据")
    df = md.get_daily_kline('RB.SHF', limit=5)
    print(f"✅ 获取到 {len(df)} 条数据")
    if not df.empty:
        print(df[['trade_date', 'open', 'high', 'low', 'close', 'vol']])
    
    # 测试2：再次查询（应该从缓存读取）
    print("\n【测试2】再次查询（验证缓存）")
    df2 = md.get_daily_kline('RB.SHF', limit=5)
    print(f"✅ 从缓存获取 {len(df2)} 条数据")
    
    # 测试3：获取主力合约
    print("\n【测试3】获取主力合约")
    main_contract = md.get_main_contract("RB")
    print(f"✅ 螺纹钢主力合约: {main_contract}")
    
    print("\n" + "=" * 60)
    print("测试完成")
