"""
API V1 路由入口
"""

from fastapi import APIRouter

from api.v1.backtest import router as backtest_router
from api.v1.trading import router as trading_router

# 创建 V1 路由
router = APIRouter(prefix="/v1")

# 注册子路由
router.include_router(backtest_router)
router.include_router(trading_router)

# 后续可以添加更多路由
# from api.v1.other import router as other_router
# router.include_router(other_router)
