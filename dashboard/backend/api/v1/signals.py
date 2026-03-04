"""
交易信号扫描 API
基于 DC EZ Money Sniper 策略状态机，从前往后逐根K线扫描，输出当前信号状态
月线趋势过滤：仅扫描月线出趋势的品种（月线D日 + MA40条件）
"""

import sys
import time
import json
import numpy as np
import pandas as pd
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from fastapi import APIRouter
from enum import Enum

# 项目路径
PROJECT_ROOT = Path(__file__).parent.parent.parent.parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "trading"))

from market_data import MarketData

router = APIRouter(prefix="/signals", tags=["交易信号"])

# ==================== 合约参数配置 ====================
SYMBOL_CONFIG = {
    "CF": {"name": "棉花", "exchange": "ZCE", "ts_code_fmt": "CF.ZCE", "contract_multiplier": 5, "price_tick": 5},
    "AU": {"name": "沪金", "exchange": "SHF", "ts_code_fmt": "AU.SHF", "contract_multiplier": 1000, "price_tick": 0.02},
    "A":  {"name": "豆一", "exchange": "DCE", "ts_code_fmt": "A.DCE", "contract_multiplier": 10, "price_tick": 1},
    "JM": {"name": "焦煤", "exchange": "DCE", "ts_code_fmt": "JM.DCE", "contract_multiplier": 60, "price_tick": 0.5},
    "TA": {"name": "PTA", "exchange": "ZCE", "ts_code_fmt": "TA.ZCE", "contract_multiplier": 5, "price_tick": 2},
    "AL": {"name": "沪铝", "exchange": "SHF", "ts_code_fmt": "AL.SHF", "contract_multiplier": 5, "price_tick": 5},
    "SH": {"name": "烧碱", "exchange": "ZCE", "ts_code_fmt": "SH.ZCE", "contract_multiplier": 30, "price_tick": 1},
    "SR": {"name": "白糖", "exchange": "ZCE", "ts_code_fmt": "SR.ZCE", "contract_multiplier": 10, "price_tick": 1},
    "I":  {"name": "铁矿石", "exchange": "DCE", "ts_code_fmt": "I.DCE", "contract_multiplier": 100, "price_tick": 0.5},
    "LC": {"name": "碳酸锂", "exchange": "GFE", "ts_code_fmt": "LC.GFE", "contract_multiplier": 1, "price_tick": 50},
    "AO": {"name": "氧化铝", "exchange": "SHF", "ts_code_fmt": "AO.SHF", "contract_multiplier": 20, "price_tick": 1},
    "P":  {"name": "棕榈油", "exchange": "DCE", "ts_code_fmt": "P.DCE", "contract_multiplier": 10, "price_tick": 2},
    "IH": {"name": "上证50", "exchange": "CFX", "ts_code_fmt": "IH.CFX", "contract_multiplier": 300, "price_tick": 0.2},
    "SN": {"name": "沪锡", "exchange": "SHF", "ts_code_fmt": "SN.SHF", "contract_multiplier": 1, "price_tick": 10},
    "HC": {"name": "热卷", "exchange": "SHF", "ts_code_fmt": "HC.SHF", "contract_multiplier": 10, "price_tick": 1},
    "RU": {"name": "橡胶", "exchange": "SHF", "ts_code_fmt": "RU.SHF", "contract_multiplier": 10, "price_tick": 5},
    "CU": {"name": "沪铜", "exchange": "SHF", "ts_code_fmt": "CU.SHF", "contract_multiplier": 5, "price_tick": 10},
    "ZN": {"name": "沪锌", "exchange": "SHF", "ts_code_fmt": "ZN.SHF", "contract_multiplier": 5, "price_tick": 5},
    "SA": {"name": "纯碱", "exchange": "ZCE", "ts_code_fmt": "SA.ZCE", "contract_multiplier": 20, "price_tick": 1},
    "SS": {"name": "不锈钢", "exchange": "SHF", "ts_code_fmt": "SS.SHF", "contract_multiplier": 5, "price_tick": 5},
    "Y":  {"name": "豆油", "exchange": "DCE", "ts_code_fmt": "Y.DCE", "contract_multiplier": 10, "price_tick": 2},
    "AP": {"name": "苹果", "exchange": "ZCE", "ts_code_fmt": "AP.ZCE", "contract_multiplier": 10, "price_tick": 1},
    "OI": {"name": "菜油", "exchange": "ZCE", "ts_code_fmt": "OI.ZCE", "contract_multiplier": 10, "price_tick": 1},
    "SP": {"name": "纸浆", "exchange": "SHF", "ts_code_fmt": "SP.SHF", "contract_multiplier": 10, "price_tick": 2},
    "M":  {"name": "豆粕", "exchange": "DCE", "ts_code_fmt": "M.DCE", "contract_multiplier": 10, "price_tick": 1},
    "EB": {"name": "苯乙烯", "exchange": "DCE", "ts_code_fmt": "EB.DCE", "contract_multiplier": 5, "price_tick": 1},
    "RM": {"name": "菜粕", "exchange": "ZCE", "ts_code_fmt": "RM.ZCE", "contract_multiplier": 10, "price_tick": 1},
    "IC": {"name": "中证500", "exchange": "CFX", "ts_code_fmt": "IC.CFX", "contract_multiplier": 200, "price_tick": 0.2},
    "IM": {"name": "中证1000", "exchange": "CFX", "ts_code_fmt": "IM.CFX", "contract_multiplier": 200, "price_tick": 0.2},
}

# 策略参数
MA_WINDOW = 40
MA5_WINDOW = 5
BREAKOUT_WINDOW = 10
ATR_WINDOW = 14
INITIAL_STOP_ATR = 0.7
RISK_PER_TRADE = 0.01
CAPITAL = 1000000.0
MAX_STOP_LOSS_PER_LOT = 5000

# 月线趋势参数
MONTHLY_MA_WINDOW = 40
MONTHLY_BREAKOUT_WINDOW = 10
# 月线趋势所需历史日线数据年数（至少4年以获取足够月线）
MONTHLY_DATA_YEARS = 5

# ==================== 月线趋势缓存 ====================
# 缓存文件路径（dashboard/backend 下）
_MONTHLY_CACHE_FILE = Path(__file__).parent.parent.parent / "monthly_trend_cache.json"
# 内存缓存：{symbol: {"active": bool, "direction": str, "date": str}}
_monthly_trend_cache: Dict = {"data": {}, "ts": 0, "ttl": 86400}  # 24小时缓存


def _resample_daily_to_monthly(df: pd.DataFrame) -> pd.DataFrame:
    """将日线数据聚合为月线数据"""
    df = df.copy()
    df['trade_date_dt'] = pd.to_datetime(df['trade_date'].astype(str))
    df['year_month'] = df['trade_date_dt'].dt.to_period('M')

    monthly = df.groupby('year_month').agg({
        'open': 'first',
        'high': 'max',
        'low': 'min',
        'close': 'last',
        'trade_date': 'last',
    }).reset_index()

    monthly = monthly.sort_values('trade_date').reset_index(drop=True)
    return monthly


def _check_monthly_trend(monthly_df: pd.DataFrame,
                         ma_window: int = 40, breakout_window: int = 10) -> Dict:
    """
    检查月线是否出趋势（同时检查做多和做空方向）：
    - 做多趋势：最新月收盘 >= 过去N月最高价 且 收盘 > MA40
    - 做空趋势：最新月收盘 <= 过去N月最低价 且 收盘 < MA40

    返回: {"active": bool, "direction": "LONG"/"SHORT"/None}
    """
    if monthly_df.empty or len(monthly_df) < 3:
        return {"active": False, "direction": None}

    closes = monthly_df['close'].values.astype(float)
    highs = monthly_df['high'].values.astype(float)
    lows = monthly_df['low'].values.astype(float)

    actual_ma = min(ma_window, len(closes) - 1)
    if actual_ma < 5:
        return {"active": False, "direction": None}

    ma40_val = np.mean(closes[-actual_ma - 1:-1])  # 不含当月
    last_close = closes[-1]

    actual_bo = min(breakout_window, len(highs) - 1)
    if actual_bo < 2:
        return {"active": False, "direction": None}

    # 做多趋势
    h_n = np.max(highs[-actual_bo - 1:-1])
    long_trend = (last_close >= h_n) and (last_close > ma40_val)

    # 做空趋势
    l_n = np.min(lows[-actual_bo - 1:-1])
    short_trend = (last_close <= l_n) and (last_close < ma40_val)

    if long_trend:
        return {"active": True, "direction": "LONG"}
    elif short_trend:
        return {"active": True, "direction": "SHORT"}
    else:
        return {"active": False, "direction": None}


def _load_monthly_cache() -> Dict:
    """从文件加载月线趋势缓存"""
    if _MONTHLY_CACHE_FILE.exists():
        try:
            with open(_MONTHLY_CACHE_FILE, 'r') as f:
                cache = json.load(f)
            # 检查缓存是否在同一天生成
            cache_date = cache.get("date", "")
            today = datetime.now().strftime("%Y-%m-%d")
            if cache_date == today:
                return cache
        except Exception:
            pass
    return {}


def _save_monthly_cache(data: Dict):
    """保存月线趋势缓存到文件"""
    cache = {
        "date": datetime.now().strftime("%Y-%m-%d"),
        "update_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "symbols": data,
    }
    try:
        with open(_MONTHLY_CACHE_FILE, 'w') as f:
            json.dump(cache, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[月线缓存] 保存失败: {e}")


def _get_monthly_trend_symbols(md: MarketData) -> Dict[str, Dict]:
    """
    获取所有月线出趋势的品种。
    优先使用当日文件缓存，否则重新计算并保存。

    返回: {symbol: {"active": True, "direction": "LONG"/"SHORT"}}
    """
    now = time.time()

    # 优先使用内存缓存
    if _monthly_trend_cache["data"] and (now - _monthly_trend_cache["ts"]) < _monthly_trend_cache["ttl"]:
        return _monthly_trend_cache["data"]

    # 尝试文件缓存
    file_cache = _load_monthly_cache()
    if file_cache and "symbols" in file_cache:
        _monthly_trend_cache["data"] = file_cache["symbols"]
        _monthly_trend_cache["ts"] = now
        print(f"[月线趋势] 从缓存加载，{len(file_cache['symbols'])} 个品种有趋势")
        return file_cache["symbols"]

    # 重新计算
    print("[月线趋势] 开始计算所有品种月线趋势...")
    end_date = datetime.now().strftime("%Y%m%d")
    start_date = (datetime.now() - timedelta(days=365 * MONTHLY_DATA_YEARS)).strftime("%Y%m%d")

    trend_symbols = {}
    for symbol, cfg in SYMBOL_CONFIG.items():
        ts_code = cfg["ts_code_fmt"]
        try:
            df = md.get_daily(ts_code, start=start_date, end=end_date)
            if df is None or len(df) < 60:
                continue

            if "trade_date" in df.columns:
                df = df.sort_values("trade_date").reset_index(drop=True)

            monthly_df = _resample_daily_to_monthly(df)
            result = _check_monthly_trend(monthly_df, MONTHLY_MA_WINDOW, MONTHLY_BREAKOUT_WINDOW)

            if result["active"]:
                trend_symbols[symbol] = result
                print(f"  {symbol}({cfg['name']}): 月线{result['direction']}趋势")
        except Exception as e:
            print(f"  {symbol}: 月线检测异常 - {e}")
            continue

    # 保存缓存
    _monthly_trend_cache["data"] = trend_symbols
    _monthly_trend_cache["ts"] = now
    _save_monthly_cache(trend_symbols)

    active_count = len(trend_symbols)
    total_count = len(SYMBOL_CONFIG)
    print(f"[月线趋势] 计算完成：{active_count}/{total_count} 个品种出趋势")

    return trend_symbols


# ==================== 状态机 ====================

class ScanState(Enum):
    WAITING_D = "WAITING_D"
    WAITING_C = "WAITING_C"
    IN_TRADE = "IN_TRADE"       # DC已成立，持仓中（含1/2/3阶段）


def _compute_atr(highs, lows, closes, window=14):
    """计算 ATR"""
    n = len(closes)
    if n < 2:
        return 0.0
    tr_list = []
    for i in range(1, n):
        tr = max(
            highs[i] - lows[i],
            abs(highs[i] - closes[i - 1]),
            abs(lows[i] - closes[i - 1]),
        )
        tr_list.append(tr)
    if len(tr_list) < window:
        return np.mean(tr_list) if tr_list else 0.0
    return np.mean(tr_list[-window:])


def _scan_symbol(symbol: str, cfg: dict, md: MarketData) -> Optional[dict]:
    """
    从前往后逐根K线驱动状态机，扫描单个品种的 DC 信号。
    返回当天的信号字典或 None。
    """
    ts_code = cfg["ts_code_fmt"]
    multiplier = cfg["contract_multiplier"]

    end_date = datetime.now().strftime("%Y%m%d")
    start_date = (datetime.now() - timedelta(days=365)).strftime("%Y%m%d")

    try:
        df = md.get_daily(ts_code, start=start_date, end=end_date)
    except Exception as e:
        print(f"[信号扫描] {symbol} 获取数据失败: {e}")
        return None

    if df is None or len(df) < MA_WINDOW + BREAKOUT_WINDOW + 5:
        return None

    if "trade_date" in df.columns:
        df = df.sort_values("trade_date").reset_index(drop=True)

    closes = df["close"].values
    highs = df["high"].values
    lows = df["low"].values
    dates = df["trade_date"].values
    n = len(closes)

    # ---- 状态机变量 ----
    state = ScanState.WAITING_D
    direction = None        # "LONG" / "SHORT"
    d_close = 0.0
    d_low = 0.0
    d_high = 0.0
    d_atr = 0.0
    d_date = ""
    c_close = 0.0
    c_date = ""
    degraded_d_close = 0.0
    has_degraded_d = False

    # 当天产生的信号
    today_signal = None
    today_signal_type = None

    # 正突检测需要昨日高低
    yesterday_high = 0.0
    yesterday_low = 0.0

    # 从第一根有效K线（需要 MA_WINDOW + BREAKOUT_WINDOW 的预热）开始
    start_idx = max(MA_WINDOW, BREAKOUT_WINDOW + 1)

    for i in range(start_idx, n):
        close_i = closes[i]
        high_i = highs[i]
        low_i = lows[i]
        date_i = str(dates[i])

        # 计算指标
        ma40 = np.mean(closes[max(0, i - MA_WINDOW + 1):i + 1])
        ma5 = np.mean(closes[max(0, i - MA5_WINDOW + 1):i + 1])
        atr = _compute_atr(
            highs[max(0, i - ATR_WINDOW):i + 1],
            lows[max(0, i - ATR_WINDOW):i + 1],
            closes[max(0, i - ATR_WINDOW):i + 1],
            ATR_WINDOW
        )

        if atr <= 0:
            yesterday_high = high_i
            yesterday_low = low_i
            continue

        # 前10根K线最高/最低（不含当日）
        highest_10 = max(highs[i - BREAKOUT_WINDOW:i])
        lowest_10 = min(lows[i - BREAKOUT_WINDOW:i])

        # 方向判断
        if close_i > ma40:
            new_dir = "LONG"
        elif close_i < ma40:
            new_dir = "SHORT"
        else:
            new_dir = None

        # 方向切换 → 全部重置
        if direction is not None and new_dir is not None and new_dir != direction:
            state = ScanState.WAITING_D
            d_close = 0.0
            d_low = 0.0
            d_high = 0.0
            d_atr = 0.0
            d_date = ""
            c_close = 0.0
            c_date = ""
            degraded_d_close = 0.0
            has_degraded_d = False

        direction = new_dir
        if direction is None:
            yesterday_high = high_i
            yesterday_low = low_i
            continue

        # 清除非当天的信号记录
        today_signal = None
        today_signal_type = None

        # ==================== 状态机驱动 ====================

        if state == ScanState.WAITING_D:
            # D日检测
            if direction == "LONG":
                if has_degraded_d:
                    is_breakout = close_i >= degraded_d_close
                else:
                    is_breakout = close_i >= highest_10
            else:
                if has_degraded_d:
                    is_breakout = close_i <= degraded_d_close
                else:
                    is_breakout = close_i <= lowest_10

            if is_breakout:
                d_close = close_i
                d_low = low_i
                d_high = high_i
                d_atr = atr
                d_date = date_i
                has_degraded_d = False
                degraded_d_close = 0.0
                state = ScanState.WAITING_C

                today_signal_type = "D日确认"
                today_signal = {
                    "d_date": d_date,
                    "d_close": d_close,
                }

        elif state == ScanState.WAITING_C:
            # D日失效检查
            if direction == "LONG":
                close5 = close_i < ma5
                break_d_extreme = close_i <= d_low
            else:
                close5 = close_i > ma5
                break_d_extreme = close_i >= d_high

            if close5 or break_d_extreme:
                # D日失效 → 降级D
                degraded_d_close = d_close
                has_degraded_d = True
                state = ScanState.WAITING_D
                # 失效后当天可能立即形成新D日，递归检查
                if direction == "LONG":
                    new_breakout = close_i >= degraded_d_close
                else:
                    new_breakout = close_i <= degraded_d_close
                if new_breakout:
                    d_close = close_i
                    d_low = low_i
                    d_high = high_i
                    d_atr = atr
                    d_date = date_i
                    has_degraded_d = False
                    degraded_d_close = 0.0
                    state = ScanState.WAITING_C
                    today_signal_type = "D日确认"
                    today_signal = {"d_date": d_date, "d_close": d_close}
            else:
                # C日确认
                if direction == "LONG":
                    is_c = close_i >= d_close
                else:
                    is_c = close_i <= d_close

                if is_c:
                    c_close = close_i
                    c_date = date_i
                    state = ScanState.IN_TRADE

                    today_signal_type = "C日进场"
                    today_signal = {
                        "d_date": d_date,
                        "d_close": d_close,
                        "c_date": c_date,
                        "c_close": c_close,
                    }

        elif state == ScanState.IN_TRADE:
            # 已在交易中，检查是否被止损/方向反转等导致退出
            # 简化：收盘跌破MA40则趋势结束，重新等D日
            if direction == "LONG":
                trend_broken = close_i < ma40
            else:
                trend_broken = close_i > ma40
            # 方向判断已在上方处理（direction 切换时会 reset）
            # 这里额外检查：如果持续在趋势中，检测正突信号
            if not trend_broken:
                # 正突检测：当日最高 >= 昨日最高（做多）
                if yesterday_high > 0 and yesterday_low > 0:
                    if direction == "LONG" and high_i >= yesterday_high:
                        today_signal_type = "正突进场"
                        today_signal = {
                            "d_date": d_date,
                            "d_close": d_close,
                            "c_date": c_date,
                            "trigger": max(close_i, yesterday_high),
                        }
                    elif direction == "SHORT" and low_i <= yesterday_low:
                        today_signal_type = "正突进场"
                        today_signal = {
                            "d_date": d_date,
                            "d_close": d_close,
                            "c_date": c_date,
                            "trigger": min(close_i, yesterday_low),
                        }

            # 趋势破坏 → 重置（但方向未变时不走上面的方向切换）
            if trend_broken:
                state = ScanState.WAITING_D
                d_close = 0.0
                d_low = 0.0
                d_high = 0.0
                d_atr = 0.0
                d_date = ""
                c_close = 0.0
                c_date = ""
                degraded_d_close = 0.0
                has_degraded_d = False
                today_signal = None
                today_signal_type = None

        # 更新昨日数据
        yesterday_high = high_i
        yesterday_low = low_i

    # ---- 扫描结束，返回最后一天的信号 ----
    if today_signal is None or today_signal_type is None or direction is None:
        return None

    # 计算当前ATR和止损
    latest_close = closes[-1]
    latest_atr = _compute_atr(highs, lows, closes, ATR_WINDOW)
    latest_ma40 = np.mean(closes[-MA_WINDOW:])

    # 止损距离：C日进场用D日ATR，其他用当前ATR
    if today_signal_type == "C日进场" and d_atr > 0:
        stop_atr = d_atr
    else:
        stop_atr = latest_atr

    stop_distance = stop_atr * INITIAL_STOP_ATR
    stop_loss_per_lot = stop_distance * multiplier

    # 过滤：止损一手 > 5000
    if stop_loss_per_lot > MAX_STOP_LOSS_PER_LOT:
        return None

    # 信号价格
    if today_signal_type == "正突进场":
        signal_price = today_signal.get("trigger", latest_close)
    else:
        signal_price = latest_close

    # 计算手数
    is_index = any(idx in symbol.upper() for idx in ["IF", "IC", "IM", "IH"])
    if is_index:
        volume = 1
    else:
        risk_amount = CAPITAL * RISK_PER_TRADE
        volume = int(risk_amount / stop_loss_per_lot) if stop_loss_per_lot > 0 else 0
        if volume < 1:
            return None

    # 止损价
    if direction == "LONG":
        stop_price = round(signal_price - stop_distance, 4)
    else:
        stop_price = round(signal_price + stop_distance, 4)

    return {
        "symbol": symbol,
        "name": cfg["name"],
        "exchange": cfg["exchange"],
        "date": str(dates[-1]),
        "signal_type": today_signal_type,
        "direction": direction,
        "price": round(signal_price, 2),
        "stop_price": round(stop_price, 2),
        "stop_distance": round(stop_distance, 2),
        "stop_loss_per_lot": round(stop_loss_per_lot, 2),
        "volume": volume,
        "atr": round(latest_atr, 4),
        "ma40": round(latest_ma40, 2),
        "multiplier": multiplier,
        "d_date": today_signal.get("d_date", d_date),
        "d_close": round(today_signal.get("d_close", d_close), 2),
        "c_date": today_signal.get("c_date", c_date),
        "state": state.value,
    }


# 缓存
_signal_cache: Dict = {"data": [], "ts": 0, "ttl": 300}


@router.get("/scan")
async def scan_signals():
    """
    扫描所有监控品种的交易信号
    基于 DC EZ Money Sniper 策略状态机（从前往后扫描）
    结果缓存 5 分钟
    """
    import time
    now = time.time()

    if _signal_cache["data"] and (now - _signal_cache["ts"]) < _signal_cache["ttl"]:
        return {
            "code": 200,
            "message": "success",
            "data": {
                "signals": _signal_cache["data"],
                "scan_time": datetime.fromtimestamp(_signal_cache["ts"]).strftime("%Y-%m-%d %H:%M:%S"),
                "cached": True,
                "strategy": "DC EZ Money Sniper",
                "total_symbols": len(SYMBOL_CONFIG),
                "signal_count": len(_signal_cache["data"]),
            }
        }

    md = MarketData(source="tinyshare")
    signals = []

    for symbol, cfg in SYMBOL_CONFIG.items():
        try:
            result = _scan_symbol(symbol, cfg, md)
            if result:
                signals.append(result)
        except Exception as e:
            print(f"[信号扫描] {symbol} 异常: {e}")
            continue

    # 按信号类型排序：C日进场 > 正突进场 > D日确认
    priority = {"C日进场": 0, "正突进场": 1, "D日确认": 2}
    signals.sort(key=lambda x: priority.get(x["signal_type"], 99))

    _signal_cache["data"] = signals
    _signal_cache["ts"] = now

    return {
        "code": 200,
        "message": "success",
        "data": {
            "signals": signals,
            "scan_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "cached": False,
            "strategy": "DC EZ Money Sniper",
            "total_symbols": len(SYMBOL_CONFIG),
            "signal_count": len(signals),
        }
    }


@router.post("/refresh")
async def refresh_signals():
    """强制刷新信号缓存（含月线趋势重新计算）"""
    _signal_cache["data"] = []
    _signal_cache["ts"] = 0
    _monthly_trend_cache["data"] = {}
    _monthly_trend_cache["ts"] = 0
    # 删除文件缓存以强制重算
    if _MONTHLY_CACHE_FILE.exists():
        _MONTHLY_CACHE_FILE.unlink()
    return await scan_signals()


@router.get("/monthly-trend")
async def get_monthly_trend():
    """
    获取所有品种的月线趋势状态
    返回哪些品种当前月线出趋势
    """
    md = MarketData(source="tinyshare")
    trend_symbols = _get_monthly_trend_symbols(md)

    result = []
    for symbol, cfg in SYMBOL_CONFIG.items():
        trend_info = trend_symbols.get(symbol, {"active": False, "direction": None})
        result.append({
            "symbol": symbol,
            "name": cfg["name"],
            "exchange": cfg["exchange"],
            "monthly_trend": trend_info["active"],
            "direction": trend_info.get("direction"),
        })

    # 有趋势的排前面
    result.sort(key=lambda x: (not x["monthly_trend"], x["symbol"]))

    active_count = sum(1 for r in result if r["monthly_trend"])

    return {
        "code": 200,
        "message": "success",
        "data": {
            "symbols": result,
            "total": len(result),
            "active_count": active_count,
            "update_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
    }
