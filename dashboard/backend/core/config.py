"""
核心配置模块
"""

from pathlib import Path
from typing import List

class Settings:
    """应用配置"""
    
    # 项目路径（backend 的父级是 dashboard，再上级是项目根目录）
    BASE_DIR = Path(__file__).parent.parent.parent.parent  # 项目根目录 patrick_quant/
    
    # 确保 data 目录存在（使用项目根目录的 data/）
    DATA_DIR = BASE_DIR / "data"
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    
    # 数据库配置
    DATABASE_URL = f"sqlite:///{DATA_DIR}/patrick_quant.db"
    
    # CORS 配置
    CORS_ORIGINS: List[str] = ["*"]
    
    # API 配置
    API_V1_PREFIX = "/api/v1"
    
    # 分页配置
    DEFAULT_PAGE_SIZE = 20
    MAX_PAGE_SIZE = 100

# 全局配置实例
settings = Settings()
