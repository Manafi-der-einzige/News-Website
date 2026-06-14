from typing import Generic, Type, TypeVar, Sequence
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from sqlalchemy.orm import Query
from app.models.models import Base

ModelType = TypeVar("ModelType", bound=Base)
CreateSchemaType = TypeVar("CreateSchemaType", bound=BaseModel)
UpdateSchemaType = TypeVar("UpdateSchemaType", bound=BaseModel)


class SQLAlchemyRepository(Generic[ModelType, CreateSchemaType, UpdateSchemaType]):
    model: Type[ModelType] = None
    _load_options: Sequence[Query] = []
    
    def __init__(self, session: AsyncSession):
        self.session = session
        
    async def get_by_id(self, obj_id: int) -> ModelType | None:
        query = select(self.model).where(self.model.id == obj_id)
        if self._load_options:
            query = query.options(*self._load_options)
        result = await self.session.execute(query)
        return result.scalars().first()
    
    async def create(self, data: CreateSchemaType) -> ModelType:
        db_obj = self.model(**data.model_dump())
        self.session.add(db_obj)
        await self.session.commit()
        return await self.get_by_id(db_obj.id)
    
    async def get_multi(self, skip: int = 0, limit: int = 10) -> list[ModelType]:
        query = select(self.model).order_by(self.model.id).offset(skip).limit(limit)
        if self._load_options:
            query = query.options(*self._load_options)
        result = await self.session.execute(query)
        return result.scalars().all()
    
    async def update(self, db_obj: ModelType, update_data: UpdateSchemaType) -> ModelType:
        update_dict = update_data.model_dump(exclude_unset=True)
        for field, value in update_dict.items():
            setattr(db_obj, field, value)
        self.session.add(db_obj)
        await self.session.commit()
        return await self.get_by_id(db_obj.id)
    
    async def delete(self, db_obj: ModelType) -> None:
        merged_obj = await self.session.merge(db_obj)
        await self.session.delete(merged_obj)
        await self.session.commit()