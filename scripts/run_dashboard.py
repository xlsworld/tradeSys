#!/usr/bin/env python3
"""
Dashboard 测试启动脚本
用于快速测试监控面板功能
"""

import subprocess
import sys
import os
import webbrowser
import time
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent

def main():
    print("=" * 60)
    print("🚀 TradingSystem Dashboard 启动器")
    print("=" * 60)
    
    # 检查依赖
    try:
        import fastapi
        import uvicorn
        print("✅ 依赖检查通过")
    except ImportError:
        print("❌ 缺少依赖，正在安装...")
        subprocess.run([sys.executable, "-m", "pip", "install", "fastapi", "uvicorn", "sqlalchemy"], check=True)
    
    # 启动后端
    print("\n📡 启动 FastAPI 后端...")
    backend_path = BASE_DIR / "dashboard" / "backend" / "main.py"
    
    # 在新进程中启动后端
    backend_process = subprocess.Popen(
        [sys.executable, str(backend_path)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=str(BASE_DIR)
    )
    
    # 等待后端启动
    print("⏳ 等待后端启动...")
    time.sleep(3)
    
    # 检查后端是否成功启动
    try:
        import requests
        response = requests.get("http://localhost:8000/", timeout=5)
        if response.status_code == 200:
            print(f"✅ 后端启动成功: {response.json()}")
        else:
            print("⚠️ 后端可能未正常启动")
    except Exception as e:
        print(f"⚠️ 后端状态检查失败: {e}")
    
    # 打开前端页面
    frontend_path = BASE_DIR / "dashboard" / "frontend" / "index.html"
    frontend_url = f"file://{frontend_path.absolute()}"
    
    print(f"\n🌐 正在打开监控面板...")
    print(f"   后端 API: http://localhost:8000")
    print(f"   前端页面: {frontend_url}")
    print(f"\n📊 API 测试链接:")
    print(f"   - 汇总数据: http://localhost:8000/api/pnl/summary")
    print(f"   - 成交记录: http://localhost:8000/api/trades")
    print(f"   - 持仓数据: http://localhost:8000/api/positions")
    
    # 尝试打开浏览器
    try:
        webbrowser.open(frontend_url)
        print("\n✅ 浏览器已打开")
    except Exception:
        print(f"\n⚠️ 请手动打开: {frontend_url}")
    
    print("\n" + "=" * 60)
    print("按 Ctrl+C 停止服务")
    print("=" * 60)
    
    try:
        # 等待后端进程
        backend_process.wait()
    except KeyboardInterrupt:
        print("\n\n🛑 正在停止服务...")
        backend_process.terminate()
        backend_process.wait()
        print("✅ 服务已停止")

if __name__ == "__main__":
    main()
