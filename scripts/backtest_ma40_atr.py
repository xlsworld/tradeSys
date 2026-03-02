"""
MA40突破 + ATR策略回测脚本
使用 tinyshare/tushare 数据
"""

import sys
sys.path.insert(0, '/root/.openclaw/workspace/patrick_quant')

from datetime import datetime, date, timedelta
import pandas as pd
import numpy as np
import json
from pathlib import Path

# 导入数据连接器
from trading.market_data.connectors.tushare_connector import create_connector


def calculate_ma(series, window):
    """计算MA"""
    return series.rolling(window=window).mean()


def calculate_atr(high, low, close, window=14):
    """计算ATR"""
    prev_close = close.shift(1)
    tr1 = high - low
    tr2 = abs(high - prev_close)
    tr3 = abs(low - prev_close)
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    return tr.rolling(window=window).mean()


def run_backtest(symbol='RB.SHF', start_date='20240101', end_date='20250226', 
                 ma_window=40, breakout_window=10, atr_window=14,
                 initial_stop_atr=0.7, trailing_trigger_atr=1.5, 
                 trailing_stop_atr=1.0, take_profit_atr=2.0,
                 data_source='mock'):
    """
    运行回测
    
    参数：
        symbol: 期货合约代码 (如 'RB.SHF' 螺纹钢)
        start_date: 开始日期 YYYYMMDD
        end_date: 结束日期 YYYYMMDD
        data_source: 数据源 'tinyshare' 或 'mock'
    """
    print(f"\n{'='*70}")
    print(f"📊 MA40突破 + ATR动态止损止盈策略回测")
    print(f"{'='*70}")
    print(f"标的: {symbol}")
    print(f"数据源: {data_source}")
    print(f"回测区间: {start_date} ~ {end_date}")
    print(f"参数配置:")
    print(f"  - MA周期: {ma_window}")
    print(f"  - 突破窗口: {breakout_window}")
    print(f"  - ATR周期: {atr_window}")
    print(f"  - 初始止损: {initial_stop_atr}ATR")
    print(f"  - 移动止盈触发: {trailing_trigger_atr}ATR")
    print(f"  - 移动止损: {trailing_stop_atr}ATR")
    print(f"  - 止盈目标: {take_profit_atr}ATR")
    print(f"{'='*70}\n")
    
    # 创建数据连接器
    try:
        connector = create_connector(data_source)
        df = connector.get_daily_kline(symbol, start_date, end_date)
    except Exception as e:
        print(f"❌ 获取数据失败: {e}")
        print("切换到模拟数据...")
        connector = create_connector('mock')
        df = connector.get_daily_kline(symbol, start_date, end_date)
    
    if df is None or len(df) < ma_window + breakout_window + 10:
        print(f"❌ 数据不足，仅有 {len(df) if df is not None else 0} 根K线")
        print(f"需要至少 {ma_window + breakout_window + 10} 根K线")
        return None
    
    print(f"✅ 获取到 {len(df)} 根K线数据")
    
    # 确保列名正确
    if 'trade_date' not in df.columns:
        df = df.reset_index()
    
    # 转换日期
    if isinstance(df['trade_date'].iloc[0], str):
        df['date'] = pd.to_datetime(df['trade_date'])
    else:
        df['date'] = pd.to_datetime(df['trade_date'])
    
    # 排序
    df = df.sort_values('date').reset_index(drop=True)
    
    # 重命名列（确保有标准列名）
    column_mapping = {
        'open': 'open',
        'high': 'high', 
        'low': 'low',
        'close': 'close'
    }
    df = df.rename(columns=column_mapping)
    
    # 计算技术指标
    df['ma40'] = calculate_ma(df['close'], ma_window)
    df['atr'] = calculate_atr(df['high'], df['low'], df['close'], atr_window)
    df['highest_10'] = df['high'].rolling(window=breakout_window).max().shift(1)
    
    print(f"✅ 技术指标计算完成\n")
    
    # 初始化回测变量
    position = 0
    cash = 1000000  # 初始资金100万
    initial_capital = cash
    
    entry_price = 0
    entry_date = None
    stop_price = 0
    highest_price = 0
    d_day_close = 0
    d_day_atr = 0
    trailing_activated = False
    d_day_confirmed = False
    
    trades = []
    equity_curve = []
    signals = []  # 记录信号
    
    for i in range(ma_window + breakout_window, len(df)):
        row = df.iloc[i]
        
        date = row['date']
        close = float(row['close'])
        high = float(row['high'])
        low = float(row['low'])
        ma40 = float(row['ma40']) if not pd.isna(row['ma40']) else 0
        atr = float(row['atr']) if not pd.isna(row['atr']) else 0
        highest_10 = float(row['highest_10']) if not pd.isna(row['highest_10']) else 0
        
        if ma40 == 0 or atr == 0 or highest_10 == 0:
            continue
        
        # 计算当前持仓市值
        position_value = position * close if position > 0 else 0
        total_equity = cash + position_value
        
        equity_curve.append({
            'date': date.strftime('%Y-%m-%d'),
            'equity': total_equity,
            'close': close,
            'ma40': ma40,
            'atr': atr,
            'position': position
        })
        
        # ========== 持仓处理 ==========
        if position > 0:
            highest_price = max(highest_price, high)
            
            # 计算浮动盈亏（ATR单位）
            current_profit_atr = (close - entry_price) / d_day_atr if d_day_atr > 0 else 0
            
            # 检查移动止盈触发
            if not trailing_activated and current_profit_atr >= trailing_trigger_atr:
                trailing_activated = True
                new_stop = entry_price + d_day_atr * trailing_stop_atr
                if new_stop > stop_price:
                    stop_price = new_stop
                    signals.append({
                        'date': date.strftime('%Y-%m-%d'),
                        'type': 'TRAILING_ACTIVATED',
                        'price': close,
                        'new_stop': stop_price,
                        'profit_atr': current_profit_atr
                    })
                    print(f"[{date.strftime('%Y-%m-%d')}] 📈 移动止盈激活! "
                          f"盈利: {current_profit_atr:.2f}ATR, 新止损: {stop_price:.2f}")
            
            # 止盈检查 (2.0 ATR)
            if current_profit_atr >= take_profit_atr:
                # 平仓
                sell_value = position * close
                cash += sell_value
                profit = (close - entry_price) * position
                profit_pct = (close - entry_price) / entry_price * 100
                
                trades.append({
                    'entry_date': entry_date.strftime('%Y-%m-%d') if entry_date else '',
                    'exit_date': date.strftime('%Y-%m-%d'),
                    'entry_price': entry_price,
                    'exit_price': close,
                    'profit': profit,
                    'profit_pct': profit_pct,
                    'exit_type': 'TAKE_PROFIT',
                    'holding_days': (date - entry_date).days if entry_date else 0
                })
                
                signals.append({
                    'date': date.strftime('%Y-%m-%d'),
                    'type': 'TAKE_PROFIT',
                    'price': close,
                    'profit': profit,
                    'profit_pct': profit_pct
                })
                
                print(f"[{date.strftime('%Y-%m-%d')}] ✅ 止盈平仓 @ {close:.2f}, "
                      f"盈亏: {profit:+,.0f} ({profit_pct:+.2f}%)")
                
                # 重置状态
                position = 0
                entry_price = 0
                entry_date = None
                stop_price = 0
                highest_price = 0
                trailing_activated = False
                d_day_confirmed = False
                d_day_close = 0
            
            # 止损检查
            elif low <= stop_price:
                exit_price = min(close, stop_price)
                sell_value = position * exit_price
                cash += sell_value
                profit = (exit_price - entry_price) * position
                profit_pct = (exit_price - entry_price) / entry_price * 100
                
                exit_type = 'TRAILING_STOP' if trailing_activated else 'INITIAL_STOP'
                
                trades.append({
                    'entry_date': entry_date.strftime('%Y-%m-%d') if entry_date else '',
                    'exit_date': date.strftime('%Y-%m-%d'),
                    'entry_price': entry_price,
                    'exit_price': exit_price,
                    'profit': profit,
                    'profit_pct': profit_pct,
                    'exit_type': exit_type,
                    'holding_days': (date - entry_date).days if entry_date else 0
                })
                
                signals.append({
                    'date': date.strftime('%Y-%m-%d'),
                    'type': exit_type,
                    'price': exit_price,
                    'profit': profit,
                    'profit_pct': profit_pct
                })
                
                print(f"[{date.strftime('%Y-%m-%d')}] ⛔ 止损平仓 @ {exit_price:.2f} ({exit_type}), "
                      f"盈亏: {profit:+,.0f} ({profit_pct:+.2f}%)")
                
                # 重置状态
                position = 0
                entry_price = 0
                entry_date = None
                stop_price = 0
                highest_price = 0
                trailing_activated = False
                d_day_confirmed = False
                d_day_close = 0
        
        # ========== 空仓入场逻辑 ==========
        elif position == 0:
            # 检查D日条件
            condition_ma = close > ma40
            condition_breakout = close > highest_10
            
            if condition_ma and condition_breakout:
                if not d_day_confirmed:
                    # D日确认
                    d_day_close = close
                    d_day_atr = atr
                    d_day_confirmed = True
                    
                    signals.append({
                        'date': date.strftime('%Y-%m-%d'),
                        'type': 'D_DAY',
                        'price': close,
                        'ma40': ma40,
                        'atr': atr,
                        'highest_10': highest_10
                    })
                    
                    print(f"[{date.strftime('%Y-%m-%d')}] 🎯 D日确认 - "
                          f"收盘: {close:.2f}, MA40: {ma40:.2f}, ATR: {atr:.4f}")
            else:
                # 检查C日
                if d_day_confirmed and d_day_close > 0:
                    if close > d_day_close:
                        # C日满足，开仓！
                        entry_price = close
                        entry_date = date
                        stop_price = entry_price - d_day_atr * initial_stop_atr
                        highest_price = entry_price
                        trailing_activated = False
                        
                        # 计算买入数量（使用90%资金，合约乘数10）
                        available_cash = cash * 0.90
                        contract_value = entry_price * 10  # 假设合约乘数10
                        position = int(available_cash / contract_value)
                        
                        if position >= 1:
                            buy_value = position * contract_value
                            margin = buy_value * 0.15  # 假设15%保证金
                            cash -= margin
                            
                            signals.append({
                                'date': date.strftime('%Y-%m-%d'),
                                'type': 'ENTRY',
                                'price': entry_price,
                                'position': position,
                                'stop_price': stop_price,
                                'take_profit': entry_price + d_day_atr * take_profit_atr
                            })
                            
                            print(f"[{date.strftime('%Y-%m-%d')}] 🚀 开仓 @ {entry_price:.2f}, "
                                  f"数量: {position}手, 保证金: {margin:,.0f}, "
                                  f"止损: {stop_price:.2f}")
                        else:
                            position = 0
                            d_day_confirmed = False
                            d_day_close = 0
                    else:
                        # C日不满足
                        signals.append({
                            'date': date.strftime('%Y-%m-%d'),
                            'type': 'C_DAY_FAILED',
                            'price': close,
                            'd_day_close': d_day_close
                        })
                        print(f"[{date.strftime('%Y-%m-%d')}] ❌ C日不满足 - "
                              f"收盘: {close:.2f} <= D日: {d_day_close:.2f}, 重置")
                        d_day_confirmed = False
                        d_day_close = 0
    
    # ========== 计算回测结果 ==========
    final_price = float(df.iloc[-1]['close'])
    position_value = position * final_price * 10 if position > 0 else 0
    final_equity = cash + position_value
    total_return = final_equity - initial_capital
    total_return_pct = total_return / initial_capital * 100
    
    # 交易统计
    total_trades = len(trades)
    win_trades = sum(1 for t in trades if t['profit'] > 0)
    loss_trades = total_trades - win_trades
    win_rate = win_trades / total_trades * 100 if total_trades > 0 else 0
    
    total_profit = sum(t['profit'] for t in trades if t['profit'] > 0)
    total_loss = abs(sum(t['profit'] for t in trades if t['profit'] < 0))
    profit_factor = total_profit / total_loss if total_loss > 0 else float('inf')
    
    avg_profit = total_profit / win_trades if win_trades > 0 else 0
    avg_loss = total_loss / loss_trades if loss_trades > 0 else 0
    avg_trade = total_return / total_trades if total_trades > 0 else 0
    
    # 计算最大回撤
    equity_df = pd.DataFrame(equity_curve)
    equity_df['peak'] = equity_df['equity'].cummax()
    equity_df['drawdown'] = (equity_df['equity'] - equity_df['peak']) / equity_df['peak'] * 100
    max_drawdown = equity_df['drawdown'].min()
    
    # 打印回测报告
    print(f"\n{'='*70}")
    print(f"📊 回测报告")
    print(f"{'='*70}")
    print(f"资金统计:")
    print(f"  初始资金: ¥{initial_capital:,.0f}")
    print(f"  最终资金: ¥{final_equity:,.0f}")
    print(f"  总收益: ¥{total_return:+,.0f} ({total_return_pct:+.2f}%)")
    print(f"  当前持仓: {position}手 (市值: ¥{position_value:,.0f})")
    
    print(f"\n交易统计:")
    print(f"  总交易次数: {total_trades}")
    print(f"  盈利次数: {win_trades}")
    print(f"  亏损次数: {loss_trades}")
    print(f"  胜率: {win_rate:.1f}%")
    print(f"  盈亏比: {profit_factor:.2f}")
    print(f"  平均盈利: ¥{avg_profit:,.0f}")
    print(f"  平均亏损: ¥{avg_loss:,.0f}")
    print(f"  平均每笔: ¥{avg_trade:+,.0f}")
    
    print(f"\n风险指标:")
    print(f"  最大回撤: {max_drawdown:.2f}%")
    print(f"  收益回撤比: {abs(total_return_pct / max_drawdown):.2f}" if max_drawdown != 0 else "  收益回撤比: N/A")
    
    print(f"\n出场类型统计:")
    tp_count = sum(1 for t in trades if t['exit_type'] == 'TAKE_PROFIT')
    is_count = sum(1 for t in trades if t['exit_type'] == 'INITIAL_STOP')
    ts_count = sum(1 for t in trades if t['exit_type'] == 'TRAILING_STOP')
    print(f"  止盈出场: {tp_count}")
    print(f"  初始止损: {is_count}")
    print(f"  移动止损: {ts_count}")
    
    print(f"{'='*70}\n")
    
    # 打印交易明细
    if trades:
        print("交易明细:")
        print("-" * 90)
        print(f"{'#':<3} {'入场日期':<12} {'出场日期':<12} {'入场价':<10} {'出场价':<10} "
              f"{'盈亏':<12} {'盈亏%':<8} {'持仓':<6} {'类型':<12}")
        print("-" * 90)
        for i, t in enumerate(trades, 1):
            print(f"{i:<3} {t['entry_date']:<12} {t['exit_date']:<12} "
                  f"{t['entry_price']:<10.2f} {t['exit_price']:<10.2f} "
                  f"{t['profit']:+,.0f}     {t['profit_pct']:+7.2f}% "
                  f"{t['holding_days']:<6} {t['exit_type']:<12}")
    
    return {
        'symbol': symbol,
        'start_date': start_date,
        'end_date': end_date,
        'initial_capital': initial_capital,
        'final_equity': final_equity,
        'total_return': total_return,
        'total_return_pct': total_return_pct,
        'total_trades': total_trades,
        'win_trades': win_trades,
        'loss_trades': loss_trades,
        'win_rate': win_rate,
        'profit_factor': profit_factor,
        'avg_profit': avg_profit,
        'avg_loss': avg_loss,
        'max_drawdown': max_drawdown,
        'trades': trades,
        'signals': signals,
        'equity_curve': equity_curve,
        'parameters': {
            'ma_window': ma_window,
            'breakout_window': breakout_window,
            'atr_window': atr_window,
            'initial_stop_atr': initial_stop_atr,
            'trailing_trigger_atr': trailing_trigger_atr,
            'trailing_stop_atr': trailing_stop_atr,
            'take_profit_atr': take_profit_atr
        }
    }


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='MA40突破+ATR策略回测')
    parser.add_argument('--symbol', type=str, default='RB.SHF', help='合约代码')
    parser.add_argument('--start', type=str, default='20240101', help='开始日期 YYYYMMDD')
    parser.add_argument('--end', type=str, default='20250226', help='结束日期 YYYYMMDD')
    parser.add_argument('--source', type=str, default='mock', choices=['tinyshare', 'mock'], 
                        help='数据源')
    parser.add_argument('--ma', type=int, default=40, help='MA周期')
    parser.add_argument('--breakout', type=int, default=10, help='突破窗口')
    parser.add_argument('--atr', type=int, default=14, help='ATR周期')
    parser.add_argument('--stop', type=float, default=0.7, help='初始止损ATR倍数')
    parser.add_argument('--trailing-trigger', type=float, default=1.5, help='移动止盈触发ATR倍数')
    parser.add_argument('--trailing-stop', type=float, default=1.0, help='移动止损ATR倍数')
    parser.add_argument('--profit', type=float, default=2.0, help='止盈目标ATR倍数')
    
    args = parser.parse_args()
    
    # 运行回测
    result = run_backtest(
        symbol=args.symbol,
        start_date=args.start,
        end_date=args.end,
        ma_window=args.ma,
        breakout_window=args.breakout,
        atr_window=args.atr,
        initial_stop_atr=args.stop,
        trailing_trigger_atr=args.trailing_trigger,
        trailing_stop_atr=args.trailing_stop,
        take_profit_atr=args.profit,
        data_source=args.source
    )
    
    # 保存结果
    if result:
        output_dir = Path('/root/.openclaw/workspace/patrick_quant/data/backtest_results')
        output_dir.mkdir(parents=True, exist_ok=True)
        
        output_file = output_dir / f"ma40_atr_{args.symbol.replace('.', '_')}_{date.today()}.json"
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        
        print(f"\n✅ 回测结果已保存: {output_file}")
        
        # 同时保存到数据库
        try:
            sys.path.insert(0, '/root/.openclaw/workspace/patrick_quant/dashboard/backend')
            from core.database import SessionLocal
            from models.database import BacktestResult
            from sqlalchemy.orm import Session
            
            db = SessionLocal()
            
            # 统计出场类型
            tp_count = sum(1 for t in result['trades'] if t['exit_type'] == 'TAKE_PROFIT')
            is_count = sum(1 for t in result['trades'] if t['exit_type'] == 'INITIAL_STOP')
            ts_count = sum(1 for t in result['trades'] if t['exit_type'] == 'TRAILING_STOP')
            
            backtest_result = BacktestResult(
                strategy_name='MA40BreakoutATR',
                vt_symbol=args.symbol,
                start_date=args.start,
                end_date=args.end,
                strategy_params=json.dumps(result['parameters']),
                initial_capital=result['initial_capital'],
                final_capital=result['final_equity'],
                total_return=result['total_return'],
                total_return_pct=result['total_return_pct'],
                total_trades=result['total_trades'],
                win_trades=result['win_trades'],
                loss_trades=result['loss_trades'],
                win_rate=result['win_rate'] / 100,
                max_drawdown=result['max_drawdown'],
                sharpe_ratio=0,  # 可后续计算
                buy_hold_return=0,
                excess_return=result['total_return_pct'],
                equity_curve=json.dumps(result['equity_curve']),
                trade_records=json.dumps(result['trades']),
                status='completed'
            )
            
            db.add(backtest_result)
            db.commit()
            db.close()
            
            print(f"✅ 回测结果已存入数据库")
        except Exception as e:
            print(f"⚠️ 保存到数据库失败: {e}")
