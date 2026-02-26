# PatrickQuant - 量化交易系统

基于 vn.py 的期货量化交易系统，包含回测、实盘、监控 Dashboard。

## 项目结构

```
patrick_quant/
├── trading/              # 交易核心（vn.py）
│   ├── strategies/       # 策略目录
│   ├── config/          # 配置文件
│   └── data/            # 历史数据
├── dashboard/           # 监控面板（独立服务）
│   ├── backend/         # FastAPI 后端
│   └── frontend/        # Vue/React 前端
├── database/            # 数据库模型
├── utils/               # 工具函数
└── scripts/             # 部署脚本
```

## 功能特性

- [x] CTP 期货实盘交易
- [x] CTA 策略回测
- [x] 订单管理
- [x] 盈亏分析 Dashboard
- [x] 实时盈亏图表
- [x] 多策略管理

## 快速开始

### 1. 安装依赖
```bash
pip install -r requirements.txt
```

### 2. 配置 CTP
编辑 `trading/config/ctp_config.json`

### 3. 启动交易引擎
```bash
python trading/run_trading.py
```

### 4. 启动 Dashboard
```bash
cd dashboard/backend && python main.py
```

## 策略开发

参考 `trading/strategies/dual_ma_strategy.py` 开发新策略。

