#!/usr/bin/env python3
"""
回测脚本 - 用于策略验证
"""

from datetime import datetime
from vnpy_ctastrategy.backtesting import BacktestingEngine, OptimizationSetting
from vnpy.trader.constant import Interval

from strategies.dual_ma_strategy import DualMaStrategy


def run_backtesting(
    class_name: str,
    vt_symbol: str,
    interval: str,
    start: datetime,
    end: datetime,
    rate: float,
    slippage: float,
    size: int,
    pricetick: float,
    capital: int,
    setting: dict
):
    """运行回测"""
    
    engine = BacktestingEngine()
    
    engine.set_parameters(
        vt_symbol=vt_symbol,
        interval=interval,
        start=start,
        end=end,
        rate=rate,          # 手续费率
        slippage=slippage,  # 滑点
        size=size,          # 合约乘数
        pricetick=pricetick,  # 价格跳动
        capital=capital     # 起始资金
    )
    
    engine.add_strategy(class_name, setting)
    
    # 加载数据
    engine.load_data()
    
    # 运行回测
    engine.run_backtesting()
    
    # 计算结果
    df = engine.calculate_result()
    
    # 生成统计指标
    statistics = engine.calculate_statistics()
    
    # 生成图表
    engine.show_chart()
    
    return statistics


if __name__ == "__main__":
    # 螺纹钢期货回测参数
    statistics = run_backtesting(
        class_name=DualMaStrategy,
        vt_symbol="rb2505.SHFE",
        interval=Interval.MINUTE,
        start=datetime(2024, 1, 1),
        end=datetime(2024, 12, 31),
        rate=0.0001,      # 万分之一手续费
        slippage=1,       # 1元滑点
        size=10,          # 螺纹钢每手10吨
        pricetick=1,      # 最小变动1元
        capital=100000,   # 10万初始资金
        setting={
            "fast_window": 5,
            "slow_window": 20,
            "fixed_size": 1
        }
    )
    
    print("\n" + "=" * 50)
    print("回测统计结果")
    print("=" * 50)
    for key, value in statistics.items():
        print(f"{key}: {value}")
