from app.models.models import Comment
from app.repositories.base_repos import SQLAlchemyRepository
from app.schemas.comment import CommentCreate, CommentUpdate
from sqlalchemy.orm import selectinload
from sqlalchemy import select
from typing import Optional


class CommentRepository(SQLAlchemyRepository[Comment, CommentCreate, CommentUpdate]):
    model = Comment
    _load_options = [
        selectinload(model.author),
        selectinload(model.news),
    ]
    
    async def get_multi(
        self, skip: int = 0, limit: int = 100, news_id: Optional[int] = None
    ) -> list[Comment]:
        query = select(self.model)
        
        if news_id:
            query = query.where(self.model.news_id == news_id)
            
        query = query.order_by(self.model.created_at.desc()).offset(skip).limit(limit)
        
        if self._load_options:
            query = query.options(*self._load_options)
            
        result = await self.session.execute(query)
        return result.scalars().all()