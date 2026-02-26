"""
PatrickQuant 行情模块

统一对外接口，支持：
- 日K线数据获取
- 分钟K线数据获取
- 周K线数据获取
- 主力合约查询

使用示例:
    from trading.market_data import MarketData
    
    md = MarketData()
    
    # 获取日K数据
    df = md.get_daily('RB.SHF', limit=5)
    
    # 获取分钟数据
    df = md.get_minute('RB.SHF', '20240225', freq='5min')
    
    # 获取主力合约
    code = md.get_main_contract('RB')
"""

from typing import Optional, Union
from datetime import date
import pandas as pd

from .manager.market_data_manager import MarketDataManager


class MarketData:
    """
    行情数据统一接口类
    
    简化版接口，隐藏底层实现细节
    """
    
    _instance: Optional['MarketData'] = None
    
    def __new__(cls, *args, **kwargs):
        """单例模式，确保全局只有一个实例"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance
    
    def __init__(self, db_path: str = None, source: str = "tinyshare"):
        """
        初始化行情数据接口
        
        Args:
            db_path: 数据库路径，默认使用项目目录
            source: 数据源类型，默认 tinyshare
        """
        # 避免重复初始化
        if self._initialized:
            return
        
        self._manager = MarketDataManager(
            db_path=db_path,
            connector_source=source
        )
        self._initialized = True
    
    def get_daily(
        self,
        ts_code: str,
        start: Union[str, date] = None,
        end: Union[str, date] = None,
        limit: int = None
    ) -> pd.DataFrame:
        """
        获取日K线数据
        
        Args:
            ts_code: 合约代码，如 'RB.SHF'
            start: 开始日期（YYYYMMDD 或 date）
            end: 结束日期（YYYYMMDD 或 date）
            limit: 限制返回条数（优先于 start）
        
        Returns:
            DataFrame 包含以下列：
            - trade_date: 交易日期
            - open: 开盘价
            - high: 最高价
            - low: 最低价
            - close: 收盘价
            - vol: 成交量
            - amount: 成交金额
            - oi: 持仓量
            - settle: 结算价
        
        Example:
            md = MarketData()
            
            # 获取最近5天数据
            df = md.get_daily('RB.SHF', limit=5)
            
            # 获取指定日期范围
            df = md.get_daily('RB.SHF', start='20240101', end='20241231')
        """
        return self._manager.get_daily_kline(ts_code, start, end, limit)
    
    def get_minute(
        self,
        ts_code: str,
        trade_date: Union[str, date],
        freq: str = '1min'
    ) -> pd.DataFrame:
        """
        获取分钟K线数据
        
        Args:
            ts_code: 合约代码
            trade_date: 交易日期
            freq: 分钟频率，可选 '1min', '5min', '15min', '30min', '60min'
        
        Returns:
            DataFrame 包含分钟K数据
        
        Example:
            df = md.get_minute('RB.SHF', '20240225', freq='5min')
        """
        return self._manager.get_minute_kline(ts_code, trade_date, freq)
    
    def get_weekly(
        self,
        ts_code: str,
        start: Union[str, date] = None,
        end: Union[str, date] = None,
        limit: int = None
    ) -> pd.DataFrame:
        """
        获取周K线数据
        
        Args:
            ts_code: 合约代码
            start: 开始日期
            end: 结束日期
            limit: 限制返回条数
        
        Returns:
            DataFrame 包含周K数据
        """
        # 处理 limit 参数
        if limit:
            if not end:
                end = date.today()
            # 周K，多取一些天数
            if not start:
                start = end - timedelta(weeks=limit+4)
        
        return self._manager.get_weekly_kline(ts_code, start, end)
    
    def get_main_contract(self, symbol: str) -> Optional[str]:
        """
        获取主力合约代码
        
        Args:
            symbol: 品种代码，如 'RB'（螺纹钢）、'CU'（沪铜）
        
        Returns:
            主力合约代码，如 'RB2505.SHFE'
        
        Example:
            md = MarketData()
            main_code = md.get_main_contract('RB')
            print(main_code)  # RB2505.SHFE
            
            # 获取主力合约日K
            df = md.get_daily(main_code, limit=10)
        """
        return self._manager.get_main_contract(symbol)
    
    def refresh(self, ts_code: str, freq: str = 'daily') -> int:
        """
        刷新数据（强制从接口获取最新数据）
        
        Args:
            ts_code: 合约代码
            freq: 数据频率
        
        Returns:
            更新的数据条数
        """
        return self._manager.refresh_data(ts_code, freq)
    
    def get_current_price(self, ts_code: str) -> Optional[float]:
        """
        获取最新价格（从日K数据中获取最新收盘价）
        
        Args:
            ts_code: 合约代码
        
        Returns:
            最新收盘价
        """
        df = self.get_daily(ts_code, limit=1)
        if not df.empty:
            return float(df.iloc[-1]['close'])
        return None


# 便捷函数：快速获取数据
def get_daily_kline(ts_code: str, limit: int = 5) -> pd.DataFrame:
    """快速获取日K数据"""
    md = MarketData()
    return md.get_daily(ts_code, limit=limit)


def get_main_contract(symbol: str) -> Optional[str]:
    """快速获取主力合约"""
    md = MarketData()
    return md.get_main_contract(symbol)


__all__ = [
    'MarketData',
    'MarketDataManager',
    'get_daily_kline',
    'get_main_contract'
]
