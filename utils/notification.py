"""
通知模块 - 支持多种通知方式
"""

import requests
import json
from datetime import datetime
from typing import Optional
from enum import Enum

class NotifyLevel(Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    TRADE = "trade"  # 成交通知


class Notifier:
    """通知器基类"""
    
    def send(self, title: str, message: str, level: NotifyLevel = NotifyLevel.INFO):
        raise NotImplementedError


class ConsoleNotifier(Notifier):
    """控制台通知（默认）"""
    
    def send(self, title: str, message: str, level: NotifyLevel = NotifyLevel.INFO):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        icons = {
            NotifyLevel.INFO: "ℹ️",
            NotifyLevel.WARNING: "⚠️",
            NotifyLevel.ERROR: "❌",
            NotifyLevel.TRADE: "💰"
        }
        icon = icons.get(level, "ℹ️")
        print(f"[{timestamp}] {icon} [{level.value.upper()}] {title}")
        print(f"  {message}")
        print()


class TelegramNotifier(Notifier):
    """Telegram Bot 通知"""
    
    def __init__(self, bot_token: str, chat_id: str):
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.api_url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    
    def send(self, title: str, message: str, level: NotifyLevel = NotifyLevel.INFO):
        try:
            icons = {
                NotifyLevel.INFO: "ℹ️",
                NotifyLevel.WARNING: "⚠️",
                NotifyLevel.ERROR: "🚨",
                NotifyLevel.TRADE: "💰"
            }
            icon = icons.get(level, "ℹ️")
            
            text = f"{icon} *{title}*\n\n{message}"
            
            payload = {
                "chat_id": self.chat_id,
                "text": text,
                "parse_mode": "Markdown"
            }
            
            response = requests.post(self.api_url, json=payload, timeout=10)
            return response.status_code == 200
        except Exception as e:
            print(f"Telegram 发送失败: {e}")
            return False


class NotificationManager:
    """通知管理器"""
    
    def __init__(self):
        self.notifiers: list[Notifier] = [ConsoleNotifier()]  # 默认控制台
    
    def add_notifier(self, notifier: Notifier):
        """添加通知渠道"""
        self.notifiers.append(notifier)
    
    def notify(self, title: str, message: str, level: NotifyLevel = NotifyLevel.INFO):
        """发送通知到所有渠道"""
        for notifier in self.notifiers:
            try:
                notifier.send(title, message, level)
            except Exception as e:
                print(f"通知发送失败: {e}")
    
    # 便捷方法
    def info(self, title: str, message: str):
        self.notify(title, message, NotifyLevel.INFO)
    
    def warning(self, title: str, message: str):
        self.notify(title, message, NotifyLevel.WARNING)
    
    def error(self, title: str, message: str):
        self.notify(title, message, NotifyLevel.ERROR)
    
    def trade(self, symbol: str, direction: str, offset: str, price: float, volume: int, pnl: float = 0):
        """成交通知"""
        title = f"成交提醒 - {symbol}"
        
        direction_str = "买入" if direction == "LONG" else "卖出"
        offset_str = "开仓" if offset == "OPEN" else "平仓"
        
        message = f"合约: {symbol}\n"
        message += f"操作: {direction_str}{offset_str}\n"
        message += f"价格: {price:.2f}\n"
        message += f"数量: {volume}手"
        
        if pnl != 0:
            pnl_str = f"+{pnl:.2f}" if pnl > 0 else f"{pnl:.2f}"
            message += f"\n盈亏: {pnl_str}"
        
        self.notify(title, message, NotifyLevel.TRADE)
    
    def daily_report(self, strategy_name: str, day_pnl: float, total_pnl: float, positions: list):
        """每日报告"""
        title = f"📊 日报 - {strategy_name}"
        
        day_pnl_str = f"+{day_pnl:.2f}" if day_pnl > 0 else f"{day_pnl:.2f}"
        total_pnl_str = f"+{total_pnl:.2f}" if total_pnl > 0 else f"{total_pnl:.2f}"
        
        message = f"今日盈亏: {day_pnl_str}\n"
        message += f"累计盈亏: {total_pnl_str}\n\n"
        message += f"当前持仓 ({len(positions)}个):\n"
        
        for pos in positions[:5]:  # 最多显示5个
            message += f"  {pos['symbol']}: {pos['direction']} {pos['volume']}手\n"
        
        self.notify(title, message, NotifyLevel.INFO)


# 全局通知管理器实例
notifier = NotificationManager()


if __name__ == "__main__":
    # 测试通知
    notifier.info("系统启动", "TradingSystem 交易系统已启动")
    notifier.trade("rb2505", "LONG", "OPEN", 3500.0, 1)
    notifier.trade("rb2505", "LONG", "CLOSE", 3550.0, 1, 500.0)
    notifier.warning("保证金不足", "当前保证金使用率超过80%")
    notifier.error("连接断开", "CTP行情连接已断开，正在重连...")
