#!/usr/bin/env python3
"""
DC EZ Money Sniper 信号扫描 - 命令行工具
用法: cd patrick_quant && python3 scan_signals.py
"""
import sys, importlib.util
sys.path.insert(0, "trading")

# 直接加载 signals 模块，避免触发 FastAPI 相关的 __init__.py
spec = importlib.util.spec_from_file_location(
    "signals",
    "dashboard/backend/api/v1/signals.py",
    submodule_search_locations=[]
)
signals_mod = importlib.util.module_from_spec(spec)
sys.modules["signals"] = signals_mod
spec.loader.exec_module(signals_mod)

_scan_symbol = signals_mod._scan_symbol
SYMBOL_CONFIG = signals_mod.SYMBOL_CONFIG
from market_data import MarketData
from datetime import datetime

def main():
    print("=" * 100)
    print(f"DC EZ Money Sniper 信号扫描 (状态机版) | {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 100)

    md = MarketData(source="tinyshare")
    signals = []
    total = len(SYMBOL_CONFIG)

    for i, (symbol, cfg) in enumerate(SYMBOL_CONFIG.items(), 1):
        print(f"[{i}/{total}] 扫描 {cfg['name']}({symbol})...", end=" ", flush=True)
        try:
            result = _scan_symbol(symbol, cfg, md)
            if result:
                signals.append(result)
                print(f"✅ {result['signal_type']} {result['direction']} (D日:{result.get('d_date','?')})")
            else:
                print("无信号")
        except Exception as e:
            print(f"❌ {e}")

    print()
    print("=" * 100)
    if not signals:
        print("未发现符合条件的交易信号")
    else:
        priority = {"C日进场": 0, "正突进场": 1, "D日确认": 2}
        signals.sort(key=lambda x: priority.get(x["signal_type"], 99))
        print(f"共发现 {len(signals)} 个信号:")
        print("-" * 100)
        for s in signals:
            arrow = "🔴做空" if s["direction"] == "SHORT" else "🟢做多"
            d_info = f"D日:{s.get('d_date', '?')}"
            c_info = f"C日:{s.get('c_date', '-')}" if s.get('c_date') else ""
            state_info = f"状态:{s.get('state', '?')}"
            print(
                f"  {s['name']:>6}({s['symbol']:>3}) | {s['signal_type']} | {arrow} "
                f"| 价格:{s['price']} | 止损:{s['stop_price']} "
                f"| 止损/手:{s['stop_loss_per_lot']}元 | 手数:{s['volume']} "
                f"| ATR:{s['atr']} | {d_info} {c_info} | {state_info}"
            )
    print("=" * 100)

if __name__ == "__main__":
    main()
