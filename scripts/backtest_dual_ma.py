#!/usr/bin/env python3
"""
双均线策略回测脚本 - 螺纹钢期货
"""

import sys
sys.path.insert(0, '/root/.openclaw/workspace/patrick_quant')

from datetime import datetime
import pandas as pd
from vnpy_ctastrategy.backtesting import BacktestingEngine, OptimizationSetting
from vnpy.trader.constant import Interval

from trading.strategies.dual_ma_strategy import DualMaStrategy


def run_backtesting(
    vt_symbol: str = "RB.SHF",
    start_date: str = "20250101",
    end_date: str = "20260226",
    fast_window: int = 5,
    slow_window: int = 20,
    fixed_size: int = 1
):
    """
    运行双均线策略回测
    """
    print("=" * 70)
    print(f"🚀 双均线策略回测 - {vt_symbol}")
    print("=" * 70)
    print(f"回测区间: {start_date} ~ {end_date}")
    print(f"策略参数: 快线={fast_window}, 慢线={slow_window}, 手数={fixed_size}")
    print("-" * 70)
    
    engine = BacktestingEngine()
    
    # 设置回测参数
    engine.set_parameters(
        vt_symbol=vt_symbol,
        interval=Interval.DAILY,
        start=datetime.strptime(start_date, "%Y%m%d"),
        end=datetime.strptime(end_date, "%Y%m%d"),
        rate=0.0001,          # 手续费率（万分之一）
        slippage=1,           # 滑点（1元）
        size=10,              # 合约乘数（螺纹钢每手10吨）
        pricetick=1,          # 最小变动价位（1元）
        capital=100000        # 起始资金（10万元）
    )
    
    # 添加策略
    engine.add_strategy(
        DualMaStrategy,
        {
            "fast_window": fast_window,
            "slow_window": slow_window,
            "fixed_size": fixed_size
        }
    )
    
    # 加载历史数据
    print("\\n📊 正在加载历史数据...")
    from trading.market_data import MarketData
    md = MarketData()
    df = md.get_daily(vt_symbol, start=start_date, end=end_date)
    
    if df.empty:
        print("❌ 未获取到历史数据")
        return None
    
    print(f"✅ 加载了 {len(df)} 条日线数据")
    
    # 手动加载数据到回测引擎（绕过默认加载）
    print("\\n🔄 开始回测...")
    engine.load_data()
    
    # 运行回测
    engine.run_backtesting()
    
    # 计算结果
    df_result = engine.calculate_result()
    statistics = engine.calculate_statistics()
    
    return statistics, df_result, engine


def print_statistics(stats: dict):
    """打印回测统计结果"""
    if not stats:
        print("❌ 无统计结果")
        return
    
    print("\\n" + "=" * 70)
    print("📈 回测统计结果")
    print("=" * 70)
    
    # 基本信息
    print(f"\\n【基本信息】")
    print(f"  回测区间: {stats.get('start_date', '--')} ~ {stats.get('end_date', '--')}")
    print(f"  总交易日: {stats.get('total_days', 0)} 天")
    print(f"  盈利天数: {stats.get('profit_days', 0)} 天")
    print(f"  亏损天数: {stats.get('loss_days', 0)} 天")
    
    # 资金情况
    print(f"\\n【资金情况】")
    print(f"  起始资金: ¥{stats.get('capital', 0):,.2f}")
    print(f"  结束资金: ¥{stats.get('end_balance', 0):,.2f}")
    print(f"  总盈亏: ¥{stats.get('total_return', 0):,.2f}")
    print(f"  收益率: {stats.get('total_return_rate', 0):.2f}%")
    
    # 风险指标
    print(f"\\n【风险指标】")
    print(f"  最大回撤: {stats.get('max_drawdown', 0):.2f}%")
    print(f"  最大回撤金额: ¥{stats.get('max_drawdown_money', 0):,.2f}")
    print(f"  夏普比率: {stats.get('sharpe_ratio', 0):.2f}")
    print(f"  收益回撤比: {stats.get('return_drawdown_ratio', 0):.2f}")
    
    # 交易统计
    print(f"\\n【交易统计】")
    print(f"  总交易次数: {stats.get('total_trade_count', 0)} 次")
    print(f"  盈利次数: {stats.get('profit_trade_count', 0)} 次")
    print(f"  亏损次数: {stats.get('loss_trade_count', 0)} 次")
    print(f"  胜率: {stats.get('win_rate', 0):.2f}%")
    print(f"  盈亏比: {stats.get('profit_loss_ratio', 0):.2f}")
    
    # 平均每笔
    print(f"\\n【平均每笔】")
    print(f"  平均盈利: ¥{stats.get('avg_profit', 0):,.2f}")
    print(f"  平均亏损: ¥{stats.get('avg_loss', 0):,.2f}")
    print(f"  最大盈利: ¥{stats.get('max_profit', 0):,.2f}")
    print(f"  最大亏损: ¥{stats.get('max_loss', 0):,.2f}")
    
    print("\\n" + "=" * 70)


if __name__ == "__main__":
    # 运行回测
    stats, df_result, engine = run_backtesting(
        vt_symbol="RB.SHF",
        start_date="20250101",
        end_date="20260226",
        fast_window=5,
        slow_window=20,
        fixed_size=1
    )
    
    if stats:
        print_statistics(stats)
        
        # 保存结果到CSV
        if df_result is not None and not df_result.empty:
            output_file = f"/root/.openclaw/workspace/patrick_quant/data/backtest_result_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            df_result.to_csv(output_file)
            print(f"\\n📁 详细结果已保存: {output_file}")
    else:
        print("\\n❌ 回测失败")
