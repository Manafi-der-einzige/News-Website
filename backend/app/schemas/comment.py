import datetime
from pydantic import BaseModel, ConfigDict
from .user import UserResponse


class NewsInCommentResponse(BaseModel):

    id: int
    title: str
    
    model_config = ConfigDict(from_attributes=True)


class CommentBase(BaseModel):
    text: str


class CommentCreate(CommentBase):
    author_id: int
    news_id: int
    
class CommentCreateIn(BaseModel):
    text: str
    news_id: int


class CommentUpdate(BaseModel):
    text: str | None = None


class CommentResponse(CommentBase):
    id: int
    created_at: datetime.datetime
    author: UserResponse
    news: NewsInCommentResponse
    
    model_config = ConfigDict(from_attributes=True)