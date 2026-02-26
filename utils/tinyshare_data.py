#!/usr/bin/env python3
"""
Tushare/Tinyshare 数据获取工具
使用 tinyshare 作为 tushare 的替代
"""

import tinyshare as ts
import pandas as pd
from datetime import datetime, timedelta
import json
from pathlib import Path

# 加载配置
CONFIG_PATH = Path(__file__).parent.parent / "config" / "tushare_config.json"
if CONFIG_PATH.exists():
    with open(CONFIG_PATH, "r") as f:
        config = json.load(f)
        ts.set_token(config.get("tushare_token"))

pro = ts.pro_api()


def get_fut_daily(ts_code: str, start_date: str = None, end_date: str = None, limit: int = 5):
    """
    获取期货日线数据
    
    Args:
        ts_code: 合约代码，如 'RB.SHF' (螺纹钢)
        start_date: 开始日期 YYYYMMDD
        end_date: 结束日期 YYYYMMDD
        limit: 返回最近 N 条数据
    """
    if not end_date:
        end_date = datetime.now().strftime("%Y%m%d")
    if not start_date:
        start_date = (datetime.now() - timedelta(days=30)).strftime("%Y%m%d")
    
    try:
        df = pro.fut_daily(ts_code=ts_code, start_date=start_date, end_date=end_date)
        if df is not None and len(df) > 0:
            df = df.sort_values('trade_date', ascending=False)
            return df.head(limit)
        return None
    except Exception as e:
        print(f"获取数据失败: {e}")
        return None


def get_fut_basic(exchange: str = None):
    """
    获取期货合约基本信息
    
    Args:
        exchange: 交易所代码 SHFE/DCE/CZCE/CFFEX/INE
    """
    try:
        df = pro.fut_basic(exchange=exchange, fut_type='2')
        return df
    except Exception as e:
        print(f"获取合约列表失败: {e}")
        return None


def get_main_contract(symbol: str = "RB"):
    """
    获取主力合约代码
    
    Args:
        symbol: 品种代码，如 'RB' (螺纹钢)
    """
    try:
        today = datetime.now().strftime("%Y%m%d")
        df = pro.fut_daily(trade_date=today)
        if df is not None:
            symbol_contracts = df[df['ts_code'].str.startswith(symbol)]
            if len(symbol_contracts) > 0:
                main_contract = symbol_contracts.loc[symbol_contracts['oi'].idxmax()]
                return main_contract['ts_code']
        return None
    except Exception as e:
        print(f"获取主力合约失败: {e}")
        return None


if __name__ == "__main__":
    # 测试：获取螺纹钢数据
    print("获取螺纹钢期货最近5个交易日数据...")
    print("合约代码: RB.SHF")
    print('='*60)
    
    df = get_fut_daily("RB.SHF", limit=5)
    
    if df is not None:
        print("\n最近5个交易日数据:")
        print('-'*60)
        display_cols = ['trade_date', 'open', 'high', 'low', 'close', 'vol', 'amount', 'oi', 'settle']
        print(df[display_cols].to_string(index=False))
    else:
        print("获取数据失败，请检查 token 是否有效")
