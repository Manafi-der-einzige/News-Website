from app.models.models import News
from app.repositories.base_repos import SQLAlchemyRepository
from app.schemas.news import NewsCreate, NewsUpdate
from sqlalchemy.orm import selectinload


class NewsRepository(SQLAlchemyRepository[News, NewsCreate, NewsUpdate]):
    model = News
    _load_options = [selectinload(model.author)]