# PatrickQuant Dashboard V2

Vue 3 + TypeScript 重构版量化交易监控面板

## 技术栈

- **框架**: Vue 3 (Composition API + <script setup>)
- **语言**: TypeScript 5
- **构建工具**: Vite 5
- **状态管理**: Pinia 2
- **UI组件库**: Element Plus
- **图表**: ECharts 5
- **HTTP客户端**: Axios
- **CSS预处理器**: SCSS

## 项目结构

```
frontend_v2/
├── src/
│   ├── api/                 # API 客户端
│   │   └── index.ts         # Dashboard & Backtest API
│   │
│   ├── components/          # 可复用组件
│   │   ├── StatsCard.vue    # 统计卡片
│   │   ├── EquityChart.vue  # 权益曲线图
│   │   ├── DailyPnlChart.vue # 每日盈亏图
│   │   ├── TradeTable.vue   # 成交记录表
│   │   ├── PositionTable.vue # 持仓表
│   │   └── BacktestTable.vue # 回测结果表
│   │
│   ├── composables/         # 组合式函数
│   │   └── useCharts.ts     # ECharts 封装
│   │
│   ├── stores/              # Pinia Store
│   │   └── dashboard.ts     # Dashboard 状态管理
│   │
│   ├── types/               # TypeScript 类型
│   │   └── index.ts         # 所有类型定义
│   │
│   ├── utils/               # 工具函数
│   │   └── formatters.ts    # 格式化函数
│   │
│   ├── App.vue              # 根组件
│   └── main.ts              # 入口文件
│
├── index.html
├── package.json
├── tsconfig.json
├── tsconfig.node.json
├── vite.config.ts
└── .env.example
```

## 安装依赖

```bash
cd dashboard/frontend_v2
npm install
```

## 开发环境

```bash
npm run dev
```

默认启动在 http://localhost:3000

## 生产构建

```bash
npm run build
```

构建输出到 `dist/` 目录

## API 代理配置

开发服务器自动代理 `/api` 到后端服务：

```typescript
// vite.config.ts
server: {
  proxy: {
    '/api': {
      target: 'http://localhost:8000',
      changeOrigin: true
    }
  }
}
```

## 主要功能

### 1. 统计面板
- 总盈亏（实时颜色标识）
- 胜率百分比
- 交易次数
- 夏普比率

### 2. 图表展示
- **权益曲线**: 带面积渐变的时间序列图
- **每日盈亏**: 红绿柱状图，支持时间范围切换

### 3. 数据表格
- 成交记录（时间、合约、方向、开平、价格、盈亏）
- 当前持仓（合约、方向、数量、开仓价、浮动盈亏）
- 回测结果列表（策略、收益率、交易数、胜率、回撤）

### 4. 回测详情
- 6个核心指标卡片
- 资金曲线图
- 标的价格曲线图

### 5. 实时刷新
- 自动刷新（默认10秒）
- 手动刷新按钮
- 刷新状态指示器

## 类型定义

```typescript
// src/types/index.ts

interface StrategySummary {
  total_pnl: number
  win_rate: number
  total_trades: number
  sharpe_ratio: number
}

interface Trade {
  id: number
  vt_symbol: string
  direction: 'LONG' | 'SHORT'
  offset: 'OPEN' | 'CLOSE'
  price: number
  volume: number
  trade_time: string
  pnl: number
}

interface BacktestResult {
  id: number
  strategy_name: string
  vt_symbol: string
  total_return_pct: number
  win_rate: number
  max_drawdown: number
  // ...
}
```

## Store API

```typescript
// 获取数据
store.fetchSummary()
store.fetchTrades(limit)
store.fetchPositions()
store.fetchEquityCurve()
store.fetchDailyPnl(days)
store.fetchBacktestResults()

// 计算属性
store.totalPnl
store.winRate
store.totalTrades
store.isPositiveReturn

// 刷新所有
store.refreshAll()
```

## 对比 V1 改进

| 方面 | V1 (单HTML) | V2 (Vue3+TS) |
|------|------------|--------------|
| 代码组织 | 单文件 600+ 行 | 模块化拆分 |
| 类型安全 | 无 | TypeScript 完整类型 |
| 状态管理 | 零散 ref | Pinia 集中管理 |
| 组件复用 | 无法复用 | 独立 .vue 组件 |
| 开发体验 | 无热更新 | Vite 极速 HMR |
| 构建优化 | 无 | Tree-shaking |
| 维护性 | 差 | 良好 |

## 环境变量

```bash
# .env.development
VITE_API_BASE_URL=http://localhost:8000

# .env.production
VITE_API_BASE_URL=/api
```

## License

MIT
