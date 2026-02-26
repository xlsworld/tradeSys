#!/usr/bin/env python3
"""
双均线策略回测 - 使用自定义数据源
螺纹钢期货 2025-2026 历史回测
"""

import sys
sys.path.insert(0, '/root/.openclaw/workspace/patrick_quant')

import pandas as pd
import numpy as np
from datetime import datetime, timedelta

print('=' * 70)
print('🚀 双均线策略回测 - 螺纹钢期货 (RB.SHF)')
print('=' * 70)

# 获取历史数据
from trading.market_data import MarketData

print('\n📊 步骤1: 加载历史数据...')
md = MarketData()
df = md.get_daily('RB.SHF', start='20250101', end='20260226')

if df.empty:
    print('❌ 未获取到历史数据')
    sys.exit(1)

print(f'✅ 获取到 {len(df)} 条日线数据')
print(f'数据区间: {df.iloc[0]["trade_date"]} ~ {df.iloc[-1]["trade_date"]}')

# 按日期排序
df = df.sort_values('trade_date').reset_index(drop=True)

print('\n📊 步骤2: 计算双均线信号...')

# 策略参数
fast_window = 5
slow_window = 20
initial_capital = 100000  # 初始资金10万
contract_size = 10        # 合约乘数10吨/手
fixed_size = 1            # 固定交易1手

# 计算均线
df['fast_ma'] = df['close'].rolling(window=fast_window).mean()
df['slow_ma'] = df['close'].rolling(window=slow_window).mean()

# 生成交易信号
df['signal'] = 0
df.loc[df['fast_ma'] > df['slow_ma'], 'signal'] = 1   # 多头信号
df.loc[df['fast_ma'] < df['slow_ma'], 'signal'] = -1  # 空头信号

# 信号变化时产生交易
df['position'] = df['signal'].shift(1)  # 当天持仓 = 前一天信号

# 删除均线未计算完成的数据
df = df.dropna(subset=['fast_ma', 'slow_ma']).reset_index(drop=True)

print(f'✅ 均线计算完成 (快线={fast_window}, 慢线={slow_window})')

print('\n📊 步骤3: 模拟交易...')

# 初始化账户
position = 0      # 当前持仓（正=多头，负=空头）
cash = initial_capital
margin = 0        # 占用保证金
trades = []       # 交易记录
daily_pnl = []    # 每日盈亏

# 手续费和滑点
commission_rate = 0.0001  # 万分之一
slippage = 1              # 滑点1元/吨

for i, row in df.iterrows():
    date = row['trade_date']
    close = row['close']
    open_price = row['open']
    high = row['high']
    low = row['low']
    
    # 目标持仓
    target_position = fixed_size if row['signal'] == 1 else (-fixed_size if row['signal'] == -1 else 0)
    
    # 仓位变化
    if target_position != position:
        # 需要交易
        trade_volume = target_position - position  # 正=买入，负=卖出
        
        # 计算成交价格（使用收盘价+滑点）
        if trade_volume > 0:
            fill_price = close + slippage  # 买入：价格向上滑点
        else:
            fill_price = close - slippage  # 卖出：价格向下滑点
        
        # 计算手续费
        trade_amount = abs(trade_volume) * contract_size * fill_price
        commission = trade_amount * commission_rate
        
        # 更新现金
        cash -= trade_volume * contract_size * fill_price - commission
        
        # 记录交易
        trades.append({
            'date': date,
            'action': '买入开仓' if trade_volume > 0 and position == 0 else 
                     '卖出开仓' if trade_volume < 0 and position == 0 else
                     '买入平仓' if trade_volume > 0 and position < 0 else
                     '卖出平仓' if trade_volume < 0 and position > 0 else '调仓',
            'volume': abs(trade_volume),
            'price': fill_price,
            'commission': commission,
            'direction': '多' if target_position > 0 else '空' if target_position < 0 else '无'
        })
        
        position = target_position
    
    # 计算当日盈亏
    position_value = position * contract_size * close
    margin = abs(position_value) * 0.15  # 假设15%保证金率
    total_asset = cash + position_value
    
    daily_pnl.append({
        'date': date,
        'close': close,
        'fast_ma': row['fast_ma'],
        'slow_ma': row['slow_ma'],
        'position': position,
        'cash': cash,
        'margin': margin,
        'position_value': position_value,
        'total_asset': total_asset,
        'signal': row['signal']
    })

# 转换为DataFrame
daily_df = pd.DataFrame(daily_pnl)
daily_df['daily_pnl'] = daily_df['total_asset'].diff()
daily_df['return_rate'] = daily_df['total_asset'] / initial_capital - 1

print(f'✅ 模拟交易完成，共产生 {len(trades)} 笔交易')

print('\n' + '=' * 70)
print('📈 回测统计结果')
print('=' * 70)

# 计算统计指标
final_asset = daily_df['total_asset'].iloc[-1]
total_return = final_asset - initial_capital
total_return_rate = (final_asset / initial_capital - 1) * 100

# 最大回撤
daily_df['cummax'] = daily_df['total_asset'].cummax()
daily_df['drawdown'] = (daily_df['total_asset'] - daily_df['cummax']) / daily_df['cummax']
max_drawdown = daily_df['drawdown'].min() * 100
max_drawdown_money = (daily_df['drawdown'] * daily_df['cummax']).min()

# 交易统计
win_trades = 0
loss_trades = 0
if len(trades) >= 2:
    # 简化计算：根据持仓变化估算每笔盈亏
    for i in range(1, len(trades)):
        if trades[i]['action'] in ['买入平仓', '卖出平仓']:
            # 找到对应的开仓
            for j in range(i-1, -1, -1):
                if trades[j]['action'] in ['买入开仓', '卖出开仓']:
                    entry_price = trades[j]['price']
                    exit_price = trades[i]['price']
                    if trades[j]['action'] == '买入开仓':  # 多头
                        pnl = (exit_price - entry_price) * contract_size * trades[i]['volume']
                    else:  # 空头
                        pnl = (entry_price - exit_price) * contract_size * trades[i]['volume']
                    
                    if pnl > 0:
                        win_trades += 1
                    else:
                        loss_trades += 1
                    break

total_trades = win_trades + loss_trades
win_rate = (win_trades / total_trades * 100) if total_trades > 0 else 0

# 夏普比率（简化计算，假设无风险利率0%）
daily_returns = daily_df['total_asset'].pct_change().dropna()
sharpe_ratio = (daily_returns.mean() / daily_returns.std()) * np.sqrt(252) if daily_returns.std() != 0 else 0

# 盈利天数
daily_pnl_values = daily_df['daily_pnl'].fillna(0)
profit_days = (daily_pnl_values > 0).sum()
loss_days = (daily_pnl_values < 0).sum()

print(f'\n【基本统计】')
print(f'  回测区间: {df.iloc[0]["trade_date"]} ~ {df.iloc[-1]["trade_date"]}')
print(f'  数据天数: {len(df)} 天')
print(f'  盈利天数: {profit_days} 天')
print(f'  亏损天数: {loss_days} 天')

print(f'\n【资金表现】')
print(f'  初始资金: ¥{initial_capital:,.2f}')
print(f'  最终资金: ¥{final_asset:,.2f}')
print(f'  总盈亏: ¥{total_return:,.2f}')
print(f'  总收益率: {total_return_rate:.2f}%')
print(f'  年化收益率: {(total_return_rate / len(df) * 252):.2f}%')

print(f'\n【风险指标】')
print(f'  最大回撤: {max_drawdown:.2f}%')
print(f'  最大回撤金额: ¥{abs(max_drawdown_money):,.2f}')
print(f'  夏普比率: {sharpe_ratio:.2f}')

print(f'\n【交易统计】')
print(f'  总交易次数: {len(trades)} 次')
print(f'  盈利次数: {win_trades} 次')
print(f'  亏损次数: {loss_trades} 次')
print(f'  胜率: {win_rate:.2f}%')

print('\n【最近交易记录】')
for trade in trades[-5:]:
    print(f'  {trade["date"]} {trade["action"]} {trade["volume"]}手 @ {trade["price"]:.0f}')

print('\n' + '=' * 70)

# 保存结果
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
output_file = f'/root/.openclaw/workspace/patrick_quant/data/backtest_rb_{timestamp}.csv'
daily_df.to_csv(output_file, index=False)
print(f'📁 详细结果已保存: {output_file}')

# 绘制权益曲线（文本形式）
print('\n📊 权益曲线走势:')
print('-' * 70)
asset_values = daily_df['total_asset'].values
n_points = min(20, len(asset_values))
step = len(asset_values) // n_points

for i in range(0, len(asset_values), step):
    date_str = daily_df.iloc[i]['date']
    asset = asset_values[i]
    pct = (asset / initial_capital - 1) * 100
    bar_len = int((pct + 10) / 2)  # 简单可视化
    bar = '█' * max(0, min(bar_len, 30))
    print(f'  {date_str} ¥{asset:>10,.0f} ({pct:>+6.2f}%) {bar}')

print('=' * 70)
