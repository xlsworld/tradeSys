#!/usr/bin/env python3
"""
CTP 连接测试脚本
用于验证 SimNow 账户配置是否正确
"""

import json
import sys
from pathlib import Path

# 加载配置
config_path = Path(__file__).parent.parent / "trading" / "config" / "ctp_config.json"

if not config_path.exists():
    print(f"❌ 配置文件不存在: {config_path}")
    sys.exit(1)

with open(config_path, "r") as f:
    config = json.load(f)

ctp_config = config.get("CTP", {})

print("=" * 60)
print("🔧 CTP 连接配置检查")
print("=" * 60)

# 检查必填项
required_fields = ["用户名", "密码", "经纪商代码", "交易服务器", "行情服务器"]
missing = []

for field in required_fields:
    if not ctp_config.get(field):
        missing.append(field)

if missing:
    print(f"\n❌ 缺少必填配置项: {', '.join(missing)}")
    print("\n请编辑 trading/config/ctp_config.json 填写以下信息:")
    print("  - 用户名: 你的 SimNow 账户")
    print("  - 密码: 你的交易密码")
    print("\n📖 详细指南: docs/simnow_guide.md")
    sys.exit(1)

print("\n✅ 配置检查通过")
print("\n📋 当前配置:")
print(f"  用户名: {ctp_config['用户名']}")
print(f"  经纪商: {ctp_config['经纪商代码']}")
print(f"  交易服务器: {ctp_config['交易服务器']}")
print(f"  行情服务器: {ctp_config['行情服务器']}")

# 检查是否是示例配置
if ctp_config["用户名"] == "你的SimNow账号" or not ctp_config["用户名"]:
    print("\n⚠️  警告: 用户名为空或仍是示例值")
    print("\n📝 配置步骤:")
    print("  1. 访问 http://www.simnow.com.cn 注册模拟账户")
    print("  2. 编辑 trading/config/ctp_config.json")
    print("  3. 填入你的用户名和密码")
    print("\n完成后再次运行此脚本验证")
    sys.exit(1)

print("\n✅ 配置已完成，可以尝试启动交易系统")
print("\n🚀 启动命令:")
print("  ./scripts/start.sh trading    # 启动实盘/模拟盘交易")
print("  ./scripts/start.sh dashboard  # 启动监控面板")
