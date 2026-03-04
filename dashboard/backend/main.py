"""
PatrickQuant Dashboard 后端
"""

import sys
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

# 延迟导入，避免循环依赖
def create_app():
    from fastapi import FastAPI
    from fastapi.middleware.cors import CORSMiddleware
    from contextlib import asynccontextmanager
    
    from api.v1 import router as v1_router
    from core.config import settings
    from core.database import init_db
    
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # 启动时初始化
        print("🚀 正在初始化数据库...")
        init_db()
        print("✅ 数据库初始化完成")
        yield
        # 关闭时清理
        print("👋 服务关闭")
    
    app = FastAPI(
        title="TradingSystem Dashboard API",
        version="1.0.0",
        description="TradingSystem 量化交易系统后端 API",
        lifespan=lifespan
    )
    
    # CORS 配置
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # 注册路由
    app.include_router(v1_router, prefix="/api")
    
    # 静态文件服务 - 提供前端 dashboard 页面
    from fastapi.responses import FileResponse
    from starlette.staticfiles import StaticFiles
    static_dir = Path(__file__).parent / "static"
    
    @app.get("/dashboard")
    async def dashboard():
        html_file = static_dir / "index.html"
        if html_file.exists():
            return FileResponse(html_file, media_type="text/html")
        return {"error": "Dashboard HTML not found"}
    
    @app.get("/")
    async def root():
        from fastapi.responses import RedirectResponse
        return RedirectResponse(url="/dashboard")
    
    @app.get("/health")
    async def health_check():
        return {"status": "healthy"}
    
    # 挂载静态资源目录（CSS/JS 等，必须放在路由注册之后）
    if static_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(static_dir / "assets")), name="static-assets")
    
    return app

# 创建应用实例
app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
