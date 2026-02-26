#!/usr/bin/env python3
"""
双均线策略回测 - 螺纹钢期货
"""
import sys
sys.path.insert(0, '/root/.openclaw/workspace/patrick_quant')

import pandas as pd
import numpy as np
from trading.market_data.db import MarketDatabase

print('=' * 70)
print('🚀 双均线策略回测 - 螺纹钢期货 (RB.SHF)')
print('🕐 回测区间: 2025-01-01 ~ 2026-02-26')
print('=' * 70)

# 加载数据
db = MarketDatabase()
result = db.get_daily_kline('RB.SHF', limit=300)
df = db.to_dataframe(result)

print(f'\n📊 加载数据: {len(df)} 条日线')
print(f'日期范围: {df["trade_date"].min()} ~ {df["trade_date"].max()}')

# 按日期排序
df = df.sort_values('trade_date').reset_index(drop=True)

# 策略参数
fast, slow = 5, 20
initial_capital = 100000
contract_size = 10  # 螺纹钢10吨/手

print(f'\n🔧 策略参数:')
print(f'  快线周期: {fast} 日')
print(f'  慢线周期: {slow} 日')
print(f'  初始资金: ¥{initial_capital:,}')
print(f'  合约乘数: {contract_size} 吨/手')

# 计算均线
df['fast_ma'] = df['close'].rolling(window=fast).mean()
df['slow_ma'] = df['close'].rolling(window=slow).mean()

# 生成交易信号
df['signal'] = 0
df.loc[df['fast_ma'] > df['slow_ma'], 'signal'] = 1   # 多头
df.loc[df['fast_ma'] < df['slow_ma'], 'signal'] = -1  # 空头

# 删除均线未计算的数据
df = df.dropna().reset_index(drop=True)

# 回测逻辑
position = 0
entry_price = 0
cash = initial_capital
trades = []
equity_curve = []

for i in range(len(df)):
    row = df.iloc[i]
    date = row['trade_date']
    close = row['close']
    signal = row['signal']
    
    # 计算目标持仓
    target_pos = signal  # 1=多, -1=空, 0=无
    
    # 仓位变化则交易
    if target_pos != position:
        # 平仓
        if position != 0:
            pnl = (close - entry_price) * position * contract_size
            cash += pnl
            trades.append({
                'date': date,
                'type': '平仓',
                'price': close,
                'pnl': pnl
            })
        
        # 开仓
        if target_pos != 0:
            position = target_pos
            entry_price = close
            trades.append({
                'date': date,
                'type': '开仓',
                'dir': '多' if target_pos > 0 else '空',
                'price': close
            })
    
    # 计算当前权益
    position_pnl = 0
    if position != 0:
        position_pnl = (close - entry_price) * position * contract_size
    
    total_equity = cash + position_pnl
    equity_curve.append({
        'date': date,
        'close': close,
        'fast_ma': row['fast_ma'],
        'slow_ma': row['slow_ma'],
        'position': position,
        'cash': cash,
        'equity': total_equity
    })

# 转换为DataFrame
equity_df = pd.DataFrame(equity_curve)
print(f"\n✅ 回测完成，共 {len(trades)} 笔交易")

# 检查列名
print(f"数据列: {list(equity_df.columns)}")

# 计算统计指标
final_equity = equity_df['equity'].iloc[-1]
total_return = final_equity - initial_capital
total_return_pct = (total_return / initial_capital) * 100

# 最大回撤
equity_df['peak'] = equity_df['equity'].cummax()
equity_df['drawdown'] = (equity_df['equity'] - equity_df['peak']) / equity_df['peak']
max_drawdown = equity_df['drawdown'].min() * 100

# 交易统计
close_trades = [t for t in trades if t['type'] == '平仓']
win_trades = [t for t in close_trades if t['pnl'] > 0]
loss_trades = [t for t in close_trades if t['pnl'] <= 0]

total_pnl = sum([t['pnl'] for t in close_trades]) if close_trades else 0
win_rate = len(win_trades) / len(close_trades) * 100 if close_trades else 0

print('\n' + '=' * 70)
print('📈 回测结果统计')
print('=' * 70)

print(f'\n【资金表现】')
print(f'  初始资金: ¥{initial_capital:,.2f}')
print(f'  最终资金: ¥{final_equity:,.2f}')
print(f'  总盈亏:   ¥{total_return:,.2f}')
print(f'  收益率:   {total_return_pct:+.2f}%')

print(f'\n【风险指标】')
print(f'  最大回撤: {max_drawdown:.2f}%')

print(f'\n【交易统计】')
print(f'  总交易次数: {len(close_trades)} 次')
print(f'  盈利次数:   {len(win_trades)} 次')
print(f'  亏损次数:   {len(loss_trades)} 次')
print(f'  胜率:       {win_rate:.1f}%')
if close_trades:
    avg_win = sum([t['pnl'] for t in win_trades]) / len(win_trades) if win_trades else 0
    avg_loss = sum([t['pnl'] for t in loss_trades]) / len(loss_trades) if loss_trades else 0
    print(f'  平均盈利:   ¥{avg_win:,.2f}')
    print(f'  平均亏损:   ¥{avg_loss:,.2f}')

print(f'\n【价格对比】')
start_price = df['close'].iloc[0]
end_price = df['close'].iloc[-1]
buy_hold_return = (end_price / start_price - 1) * 100
print(f'  起始价格: {start_price:.0f}')
print(f'  结束价格: {end_price:.0f}')
print(f'  买入持有收益: {buy_hold_return:+.2f}%')
print(f'  策略超额收益: {(total_return_pct - buy_hold_return):+.2f}%')

print('\n【最近交易记录】')
for t in trades[-8:]:
    if t['type'] == '平仓':
        print(f"  {t['date']} 平仓 @{t['price']:.0f} 盈亏: ¥{t['pnl']:+,.0f}")
    else:
        print(f"  {t['date']} {t['type']}{t['dir']} @{t['price']:.0f}")

# 权益曲线（文本可视化）
print('\n【权益曲线走势】')
print('-' * 70)
n_points = min(15, len(equity_df))
step = len(equity_df) // n_points

for i in range(0, len(equity_df), step):
    row = equity_df.iloc[i]
    pct = (row['equity'] / initial_capital - 1) * 100
    bar_len = int(min(max(pct + 10, 0), 25))
    bar = '█' * bar_len
    print(f" {row['date']}  ¥{row['equity']:>9,.0f}  ({pct:>+5.1f}%) {bar}")

print('=' * 70)

# 保存结果
output = f'/root/.openclaw/workspace/patrick_quant/data/backtest_result_rb.csv'
equity_df.to_csv(output, index=False)
print(f'\n💾 详细数据已保存: {output}')
