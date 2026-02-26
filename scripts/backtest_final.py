#!/usr/bin/env python3
import sys
sys.path.insert(0, '/root/.openclaw/workspace/patrick_quant')

import pandas as pd
import numpy as np
from trading.market_data.db import MarketDatabase

print('=' * 70)
print('🚀 双均线策略回测 - 螺纹钢期货 (RB.SHF)')
print('=' * 70)

# 加载数据
db = MarketDatabase()
result = db.get_daily_kline('RB.SHF')
df = db.to_dataframe(result)

print(f'\n📊 原始数据: {len(df)} 条日线')
df = df.sort_values('trade_date').reset_index(drop=True)

# 策略参数
fast, slow = 5, 20
initial_capital = 100000
contract_size = 10

print(f'策略参数: 快线={fast}, 慢线={slow}')

# 计算均线
df['fast_ma'] = df['close'].rolling(window=fast).mean()
df['slow_ma'] = df['close'].rolling(window=slow).mean()

# 只删除有NaN的行（前19行因为慢线20周期会有NaN）
df = df[df['slow_ma'].notna()].copy()

print(f'计算均线后: {len(df)} 条可用数据')

# 生成信号
df['signal'] = 0
df.loc[df['fast_ma'] > df['slow_ma'], 'signal'] = 1
df.loc[df['fast_ma'] < df['slow_ma'], 'signal'] = -1

# 回测
position = 0
entry_price = 0
cash = initial_capital
trades = []

for i in range(len(df)):
    row = df.iloc[i]
    close = row['close']
    signal = row['signal']
    
    if signal != position:
        if position != 0:  # 平仓
            pnl = (close - entry_price) * position * contract_size
            cash += pnl
            trades.append({'date': row['trade_date'], 'type': '平', 'pnl': pnl})
        
        if signal != 0:  # 开仓
            position = signal
            entry_price = close
            trades.append({'date': row['trade_date'], 'type': '开', 'dir': '多' if signal > 0 else '空', 'price': close})

# 最终平仓
if position != 0:
    final_close = df.iloc[-1]['close']
    pnl = (final_close - entry_price) * position * contract_size
    cash += pnl
    trades.append({'date': df.iloc[-1]['trade_date'], 'type': '平(终)', 'pnl': pnl})

# 统计
close_trades = [t for t in trades if 'pnl' in t]
win_trades = [t for t in close_trades if t['pnl'] > 0]
loss_trades = [t for t in close_trades if t['pnl'] <= 0]

final_capital = cash
total_return = final_capital - initial_capital
total_return_pct = (total_return / initial_capital) * 100

start_price = df['close'].iloc[0]
end_price = df['close'].iloc[-1]
buy_hold = (end_price / start_price - 1) * 100

print('\n' + '=' * 70)
print('📈 回测结果')
print('=' * 70)
print(f'\n【资金表现】')
print(f'  初始资金: ¥{initial_capital:,.2f}')
print(f'  最终资金: ¥{final_capital:,.2f}')
print(f'  总盈亏:   ¥{total_return:,.2f} ({total_return_pct:+.2f}%)')

print(f'\n【交易统计】')
print(f'  交易次数: {len(close_trades)} 次')
print(f'  盈利次数: {len(win_trades)} 次')
print(f'  亏损次数: {len(loss_trades)} 次')
print(f'  胜率:     {len(win_trades)/max(len(close_trades),1)*100:.1f}%')

print(f'\n【对比分析】')
print(f'  买入持有: {buy_hold:+.2f}%')
print(f'  策略超额: {(total_return_pct - buy_hold):+.2f}%')

print(f'\n【最近交易】')
for t in trades[-6:]:
    if 'pnl' in t:
        print(f"  {t['date']} {t['type']} 盈亏: ¥{t['pnl']:+,.0f}")
    else:
        print(f"  {t['date']} {t['type']}{t['dir']} @{t['price']:.0f}")

print('=' * 70)
