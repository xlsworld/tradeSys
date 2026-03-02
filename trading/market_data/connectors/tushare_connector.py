"""
行情数据源连接器
封装 Tushare/Tinyshare 接口
"""

import time
import threading
from datetime import datetime, date, timedelta
from typing import List, Dict, Any, Optional
import pandas as pd


class RateLimiter:
    """简单的滑动窗口限流器"""

    def __init__(self, max_calls: int = 110, period: float = 60.0):
        """
        Args:
            max_calls: 时间窗口内最大调用次数（留点余量，接口限制120）
            period: 时间窗口（秒）
        """
        self.max_calls = max_calls
        self.period = period
        self._calls: list = []
        self._lock = threading.Lock()

    def wait(self):
        """在调用 API 前调用此方法，会自动等待直到不超限"""
        with self._lock:
            now = time.monotonic()
            # 清除过期记录
            self._calls = [t for t in self._calls if now - t < self.period]
            if len(self._calls) >= self.max_calls:
                sleep_time = self.period - (now - self._calls[0]) + 0.1
                if sleep_time > 0:
                    print(f"  ⏳ API 限流，等待 {sleep_time:.1f}s ...")
                    time.sleep(sleep_time)
                    now = time.monotonic()
                    self._calls = [t for t in self._calls if now - t < self.period]
            self._calls.append(time.monotonic())


# 全局限流器实例（120次/分钟，留10次余量 -> 110）
_rate_limiter = RateLimiter(max_calls=110, period=60.0)


class DataSourceConnector:
    """数据源连接器基类"""
    
    def get_daily_kline(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
        """获取日K线数据"""
        raise NotImplementedError
    
    def get_minute_kline(self, ts_code: str, trade_date: str, freq: str = '1min') -> pd.DataFrame:
        """获取分钟K线数据"""
        raise NotImplementedError
    
    def get_weekly_kline(self, ts_code: str, start_date: str, end_date: str) -> pd.DataFrame:
        """获取周K线数据"""
        raise NotImplementedError


class TinyshareConnector(DataSourceConnector):
    """Tinyshare 数据源连接器"""
    
    def __init__(self, token: str = None):
        """
        初始化连接器
        
        Args:
            token: Tinyshare 授权码，默认从配置文件读取
        """
        import tinyshare as ts
        
        if token:
            ts.set_token(token)
        else:
            # 尝试从配置文件读取
            try:
                import json
                from pathlib import Path
                config_path = Path(__file__).parent.parent.parent.parent / "config" / "tushare_config.json"
                with open(config_path) as f:
                    config = json.load(f)
                    ts.set_token(config.get("tushare_token"))
            except Exception as e:
                print(f"警告: 未找到 token 配置: {e}")
        
        self.pro = ts.pro_api()
        self.source_name = "tinyshare"
    
    def get_daily_kline(self, ts_code: str, start_date: str = None, end_date: str = None) -> pd.DataFrame:
        """
        获取期货日K线数据
        
        Args:
            ts_code: 合约代码，如 'RB.SHF'
            start_date: 开始日期 YYYYMMDD
            end_date: 结束日期 YYYYMMDD
        
        Returns:
            DataFrame 包含日K数据
        """
        if not end_date:
            end_date = datetime.now().strftime("%Y%m%d")
        if not start_date:
            start_date = (datetime.now() - timedelta(days=365)).strftime("%Y%m%d")
        
        try:
            _rate_limiter.wait()
            df = self.pro.fut_daily(ts_code=ts_code, start_date=start_date, end_date=end_date)
            if df is not None and len(df) > 0:
                # 标准化列名
                df = df.rename(columns={
                    'trade_date': 'trade_date_str'
                })
                # 转换日期格式
                df['trade_date'] = pd.to_datetime(df['trade_date_str']).dt.date
                # 排序
                df = df.sort_values('trade_date', ascending=True)
                return df
            return pd.DataFrame()
        except Exception as e:
            print(f"获取日K线失败 [{ts_code}]: {e}")
            return pd.DataFrame()
    
    def get_minute_kline(self, ts_code: str, trade_date: str, freq: str = '1min') -> pd.DataFrame:
        """
        获取期货分钟K线数据
        
        Args:
            ts_code: 合约代码
            trade_date: 交易日期 YYYYMMDD
            freq: 分钟频率 1min/5min/15min/30min/60min
        
        Returns:
            DataFrame 包含分钟K数据
        """
        try:
            # 使用 rt_fut_min 接口获取实时分钟数据
            # 或使用 fut_min 获取历史分钟数据
            freq_map = {
                '1min': '1MIN',
                '5min': '5MIN',
                '15min': '15MIN',
                '30min': '30MIN',
                '60min': '60MIN'
            }
            api_freq = freq_map.get(freq, '1MIN')
            
            # 注意：实际接口可能需要调整
            _rate_limiter.wait()
            df = self.pro.rt_fut_min(ts_code=ts_code, freq=api_freq)
            if df is not None and len(df) > 0:
                return df
            return pd.DataFrame()
        except Exception as e:
            print(f"获取分钟K线失败 [{ts_code}]: {e}")
            return pd.DataFrame()
    
    def get_weekly_kline(self, ts_code: str, start_date: str = None, end_date: str = None) -> pd.DataFrame:
        """
        获取期货周K线数据
        
        通过日K数据聚合生成
        """
        # 先获取日K数据
        daily_df = self.get_daily_kline(ts_code, start_date, end_date)
        if daily_df.empty:
            return pd.DataFrame()
        
        # 按周聚合
        daily_df['trade_date'] = pd.to_datetime(daily_df['trade_date'])
        daily_df.set_index('trade_date', inplace=True)
        
        weekly_df = pd.DataFrame()
        weekly_df['open'] = daily_df['open'].resample('W-FRI').first()
        weekly_df['high'] = daily_df['high'].resample('W-FRI').max()
        weekly_df['low'] = daily_df['low'].resample('W-FRI').min()
        weekly_df['close'] = daily_df['close'].resample('W-FRI').last()
        weekly_df['vol'] = daily_df['vol'].resample('W-FRI').sum()
        weekly_df['amount'] = daily_df['amount'].resample('W-FRI').sum()
        weekly_df['oi'] = daily_df['oi'].resample('W-FRI').last()
        weekly_df['settle'] = daily_df['settle'].resample('W-FRI').last()
        
        weekly_df = weekly_df.dropna()
        weekly_df.reset_index(inplace=True)
        weekly_df['trade_date'] = weekly_df['trade_date'].dt.date
        
        return weekly_df
    
    def get_fut_basic(self, exchange: str = None) -> pd.DataFrame:
        """获取期货合约基本信息"""
        try:
            _rate_limiter.wait()
            df = self.pro.fut_basic(exchange=exchange, fut_type='2')
            return df if df is not None else pd.DataFrame()
        except Exception as e:
            print(f"获取合约列表失败: {e}")
            return pd.DataFrame()
    
    def get_main_contract(self, symbol: str = "RB") -> Optional[str]:
        """获取主力合约代码"""
        try:
            today = datetime.now().strftime("%Y%m%d")
            _rate_limiter.wait()
            df = self.pro.fut_daily(trade_date=today)
            if df is not None:
                symbol_contracts = df[df['ts_code'].str.startswith(symbol)]
                if len(symbol_contracts) > 0:
                    main_contract = symbol_contracts.loc[symbol_contracts['oi'].idxmax()]
                    return main_contract['ts_code']
            return None
        except Exception as e:
            print(f"获取主力合约失败: {e}")
            return None


class MockConnector(DataSourceConnector):
    """模拟数据源（用于测试）"""
    
    def get_daily_kline(self, ts_code: str, start_date: str = None, end_date: str = None) -> pd.DataFrame:
        """生成模拟日K数据"""
        import numpy as np
        
        start = datetime.strptime(start_date, "%Y%m%d") if start_date else datetime.now() - timedelta(days=30)
        end = datetime.strptime(end_date, "%Y%m%d") if end_date else datetime.now()
        
        dates = pd.date_range(start=start, end=end, freq='B')  # 工作日
        n = len(dates)
        
        base_price = 3500
        prices = base_price + np.cumsum(np.random.randn(n) * 20)
        
        df = pd.DataFrame({
            'trade_date': dates.date,
            'open': prices + np.random.randn(n) * 5,
            'high': prices + np.abs(np.random.randn(n)) * 10 + 5,
            'low': prices - np.abs(np.random.randn(n)) * 10 - 5,
            'close': prices + np.random.randn(n) * 5,
            'vol': np.random.randint(100000, 1000000, n),
            'amount': np.random.randint(1000000, 10000000, n) / 10000,
            'oi': np.random.randint(1000000, 2000000, n),
            'settle': prices
        })
        
        return df


def create_connector(source: str = "tinyshare", **kwargs) -> DataSourceConnector:
    """
    创建数据源连接器工厂函数
    
    Args:
        source: 数据源类型，可选 "tinyshare", "mock"
        **kwargs: 连接器特定参数
    
    Returns:
        DataSourceConnector 实例
    """
    if source == "tinyshare":
        return TinyshareConnector(**kwargs)
    elif source == "mock":
        return MockConnector()
    else:
        raise ValueError(f"未知的数据源类型: {source}")


if __name__ == "__main__":
    # 测试连接器
    print("测试 Tinyshare 连接器...")
    
    conn = create_connector("tinyshare")
    
    # 测试获取日K
    print("\n获取螺纹钢日K数据...")
    df = conn.get_daily_kline("RB.SHF", limit=5)
    print(f"获取到 {len(df)} 条数据")
    
    if not df.empty:
        print(df[['trade_date', 'open', 'high', 'low', 'close', 'vol']].head())
    
    # 测试获取主力合约
    print("\n获取主力合约...")
    main_contract = conn.get_main_contract("RB")
    print(f"螺纹钢主力合约: {main_contract}")
