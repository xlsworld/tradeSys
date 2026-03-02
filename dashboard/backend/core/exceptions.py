"""
自定义异常模块
"""

from fastapi import HTTPException

class BusinessException(Exception):
    """业务异常基类"""
    def __init__(self, message: str, code: int = 400):
        self.message = message
        self.code = code
        super().__init__(self.message)

class NotFoundException(BusinessException):
    """资源不存在"""
    def __init__(self, resource: str = "资源"):
        super().__init__(f"{resource}不存在", 404)

class ValidationException(BusinessException):
    """参数验证失败"""
    def __init__(self, message: str = "参数错误"):
        super().__init__(message, 422)

class DatabaseException(BusinessException):
    """数据库操作失败"""
    def __init__(self, message: str = "数据库操作失败"):
        super().__init__(message, 500)
