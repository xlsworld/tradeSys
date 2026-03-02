"""
数据访问层 (Repository Layer)
封装所有数据库操作
"""

from typing import List, Optional, Type, TypeVar, Generic
from sqlalchemy.orm import Session

T = TypeVar('T')

class BaseRepository(Generic[T]):
    """基础数据访问类"""
    
    def __init__(self, db: Session, model: Type[T]):
        self.db = db
        self.model = model
    
    def get_by_id(self, id: int) -> Optional[T]:
        """根据ID获取"""
        return self.db.query(self.model).filter(self.model.id == id).first()
    
    def get_all(self, skip: int = 0, limit: int = 100) -> List[T]:
        """获取列表"""
        return self.db.query(self.model).offset(skip).limit(limit).all()
    
    def create(self, obj: T) -> T:
        """创建"""
        self.db.add(obj)
        self.db.commit()
        self.db.refresh(obj)
        return obj
    
    def update(self, obj: T) -> T:
        """更新"""
        self.db.commit()
        self.db.refresh(obj)
        return obj
    
    def delete(self, obj: T) -> None:
        """删除"""
        self.db.delete(obj)
        self.db.commit()
