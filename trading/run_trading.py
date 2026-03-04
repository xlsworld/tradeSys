#!/usr/bin/env python3
"""
TradingSystem 交易引擎主程序
无界面运行 CTA 策略
"""

import multiprocessing
import sys
import json
from time import sleep
from datetime import datetime, time
from pathlib import Path

from vnpy.event import EventEngine
from vnpy.trader.setting import SETTINGS
from vnpy.trader.engine import MainEngine, LogEngine
from vnpy.trader.logger import INFO, logger
from vnpy.trader.event import EVENT_TRADE, EVENT_ORDER, EVENT_LOG

from vnpy_ctp import CtpGateway
from vnpy_ctastrategy import CtaStrategyApp, CtaEngine
from vnpy_ctastrategy.base import EVENT_CTA_LOG

# 添加通知模块
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
from utils.notification import notifier, NotificationManager, NotifyLevel


# ============ 配置 ============
BASE_DIR = Path(__file__).parent
CONFIG_PATH = BASE_DIR / "config" / "ctp_config.json"

# 加载配置
with open(CONFIG_PATH, "r", encoding="utf-8") as f:
    CONFIG = json.load(f)

# 日志配置
SETTINGS["log.active"] = True
SETTINGS["log.level"] = INFO
SETTINGS["log.console"] = True
SETTINGS["log.file"] = True

# 交易时间段（期货日盘+夜盘）
DAY_START = time(8, 45)
DAY_END = time(15, 0)
NIGHT_START = time(20, 45)
NIGHT_END = time(2, 45)


def check_trading_period() -> bool:
    """检查当前是否在交易时间段"""
    current_time = datetime.now().time()
    
    if (
        (current_time >= DAY_START and current_time <= DAY_END)
        or (current_time >= NIGHT_START)
        or (current_time <= NIGHT_END)
    ):
        return True
    return False


def run_child() -> None:
    """
    子进程：运行交易引擎
    """
    # 创建事件引擎
    event_engine: EventEngine = EventEngine()
    main_engine: MainEngine = MainEngine(event_engine)
    
    # 添加 CTP 接口
    main_engine.add_gateway(CtpGateway)
    
    # 添加 CTA 策略应用
    cta_engine: CtaEngine = main_engine.add_app(CtaStrategyApp)
    logger.info("主引擎创建成功")
    notifier.info("系统启动", "PatrickQuant 交易引擎已启动")
    
    # 注册日志事件
    log_engine: LogEngine = main_engine.get_engine("log")
    event_engine.register(EVENT_CTA_LOG, log_engine.process_log_event)
    
    # 注册成交事件 - 发送通知
    def on_trade(event):
        trade = event.data
        notifier.trade(
            symbol=trade.vt_symbol,
            direction=trade.direction.value,
            offset=trade.offset.value,
            price=trade.price,
            volume=trade.volume,
            pnl=getattr(trade, 'pnl', 0)
        )
    event_engine.register(EVENT_TRADE, on_trade)
    
    # 注册错误事件 - 发送通知
    def on_error(event):
        error = event.data
        notifier.error("交易错误", f"错误码: {error.error_id}, 信息: {error.error_msg}")
    event_engine.register(EVENT_LOG, on_error)
    
    logger.info("注册事件监听完成")
    
    # 连接 CTP
    ctp_setting = CONFIG["CTP"]
    main_engine.connect(ctp_setting, "CTP")
    logger.info(f"连接 CTP 接口: {ctp_setting['交易服务器']}")
    
    # 等待连接成功
    sleep(10)
    
    # 初始化 CTA 引擎
    cta_engine.init_engine()
    logger.info("CTA 策略引擎初始化完成")
    
    # 添加策略
    for strategy_name, strategy_config in CONFIG["策略"].items():
        cta_engine.add_strategy(
            class_name=strategy_config["class_name"],
            strategy_name=strategy_name,
            vt_symbol=strategy_config["vt_symbol"],
            setting=strategy_config["setting"]
        )
        logger.info(f"添加策略: {strategy_name}")
    
    # 初始化所有策略
    cta_engine.init_all_strategies()
    sleep(60)  # 等待策略初始化完成
    logger.info("CTA 策略全部初始化")
    
    # 启动所有策略
    cta_engine.start_all_strategies()
    logger.info("CTA 策略全部启动")
    
    # 主循环
    while True:
        sleep(10)
        
        # 非交易时间退出
        if not check_trading_period():
            logger.info("非交易时间，关闭交易引擎")
            
            # 停止所有策略
            cta_engine.stop_all_strategies()
            sleep(5)
            
            # 关闭引擎
            main_engine.close()
            sys.exit(0)


def run_parent() -> None:
    """
    父进程：守护进程，控制交易时间段
    """
    print("=" * 50)
    print("TradingSystem 交易引擎守护进程")
    print("=" * 50)
    
    child_process = None
    
    while True:
        trading = check_trading_period()
        
        # 交易时间启动子进程
        if trading and child_process is None:
            print(f"[{datetime.now()}] 交易时间，启动交易引擎")
            child_process = multiprocessing.Process(target=run_child)
            child_process.start()
            print(f"[{datetime.now()}] 交易引擎启动成功，PID: {child_process.pid}")
        
        # 非交易时间关闭子进程
        if not trading and child_process is not None:
            if not child_process.is_alive():
                child_process = None
                print(f"[{datetime.now()}] 交易引擎已关闭")
        
        sleep(5)


if __name__ == "__main__":
    run_parent()
