# PatrickQuant 重构规划

## 后端架构 (Python FastAPI)

```
dashboard/backend/
├── api/                    # 接口层 (Controllers)
│   ├── v1/
│   │   ├── __init__.py
│   │   ├── trading.py      # 交易相关接口
│   │   ├── backtest.py     # 回测相关接口
│   │   ├── market.py       # 行情相关接口
│   │   └── system.py       # 系统相关接口
│   └── deps.py             # 依赖注入
├── core/                   # 核心配置
│   ├── config.py           # 全局配置
│   ├── security.py         # 安全相关
│   └── exceptions.py       # 自定义异常
├── services/               # 业务层 (Services)
│   ├── __init__.py
│   ├── trading_service.py
│   ├── backtest_service.py
│   ├── market_service.py
│   └── base_service.py
├── repositories/           # 数据层 (DAO)
│   ├── __init__.py
│   ├── base_repository.py
│   ├── trade_repository.py
│   ├── backtest_repository.py
│   └── market_repository.py
├── models/                 # 数据模型
│   ├── __init__.py
│   ├── schemas.py          # Pydantic 模型
│   └── database.py         # SQLAlchemy 模型
├── utils/                  # 工具函数
│   ├── __init__.py
│   ├── logger.py
│   └── helpers.py
└── main.py                 # 应用入口
```

## 前端架构 (Vue3 + TypeScript + Vite)

```
dashboard/frontend/
├── src/
│   ├── api/                # API 接口封装
│   ├── assets/             # 静态资源
│   ├── components/         # 公共组件
│   ├── composables/        # 组合式函数
│   ├── layouts/            # 布局组件
│   ├── router/             # 路由配置
│   ├── stores/             # Pinia 状态管理
│   ├── styles/             # 样式文件
│   ├── types/              # TypeScript 类型
│   ├── utils/              # 工具函数
│   └── views/              # 页面视图
├── package.json
├── tsconfig.json
└── vite.config.ts
```

## 技术栈

**后端:**
- FastAPI (现代异步 Web 框架)
- SQLAlchemy 2.0 (ORM)
- Pydantic V2 (数据验证)
- Alembic (数据库迁移)
- Uvicorn (ASGI 服务器)

**前端:**
- Vue 3 (组合式 API)
- TypeScript (类型安全)
- Vite (构建工具)
- Element Plus (UI 组件库)
- Pinia (状态管理)
- Vue Router (路由)
- Axios (HTTP 客户端)
- ECharts (图表)
