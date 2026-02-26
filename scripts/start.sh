#!/bin/bash
# 一键启动脚本

echo "=================================="
echo "PatrickQuant 交易系统启动"
echo "=================================="

# 获取脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR/.."

# 检查 Python
if ! command -v python3 &> /dev/null; then
    echo "错误: 未找到 python3"
    exit 1
fi

# 创建数据目录
mkdir -p data logs

# 启动参数
MODE=${1:-"dashboard"}  # 默认只启动 dashboard

case $MODE in
    trading)
        echo "启动交易引擎..."
        python3 trading/run_trading.py
        ;;
    backtest)
        echo "启动回测..."
        python3 trading/run_backtest.py
        ;;
    dashboard)
        echo "启动 Dashboard 后端..."
        cd dashboard/backend
        python3 main.py &
        DASHBOARD_PID=$!
        cd ../..
        
        echo "Dashboard 已启动: http://localhost:8000"
        echo "前端页面: file://$(pwd)/dashboard/frontend/index.html"
        echo ""
        echo "按 Ctrl+C 停止"
        
        wait $DASHBOARD_PID
        ;;
    all)
        echo "启动交易引擎和 Dashboard..."
        python3 trading/run_trading.py &
        TRADING_PID=$!
        
        sleep 5
        
        cd dashboard/backend
        python3 main.py &
        DASHBOARD_PID=$!
        
        echo "交易引擎 PID: $TRADING_PID"
        echo "Dashboard PID: $DASHBOARD_PID"
        echo "Dashboard: http://localhost:8000"
        
        wait
        ;;
    *)
        echo "用法: ./start.sh [trading|backtest|dashboard|all]"
        echo "  trading   - 启动交易引擎"
        echo "  backtest  - 运行回测"
        echo "  dashboard - 启动监控面板 (默认)"
        echo "  all       - 同时启动交易和面板"
        exit 1
        ;;
esac
