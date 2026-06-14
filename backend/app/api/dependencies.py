from typing import Annotated
from redis.asyncio import Redis

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.cache import get_redis_client
from app.db.session import get_db_session
from app.models.models import Comment, News, User
from app.repositories.comment_repos import CommentRepository
from app.repositories.news_repos import NewsRepository
from app.repositories.user_repos import UserRepository
from app.schemas.role import UserRole
from app.services.auth_service import AuthService
from app.services.comment_service import CommentService
from app.services.news_service import NewsService
from app.services.user_service import UserService

DBSession = Annotated[AsyncSession, Depends(get_db_session)]
RedisClient = Annotated[Redis, Depends(get_redis_client)]


def get_user_repo(session: DBSession) -> UserRepository:
    return UserRepository(session)


UserRepoDep = Annotated[UserRepository, Depends(get_user_repo)]


def get_news_repo(session: DBSession) -> NewsRepository:
    return NewsRepository(session)


NewsRepoDep = Annotated[NewsRepository, Depends(get_news_repo)]


def get_comment_repo(session: DBSession) -> CommentRepository:
    return CommentRepository(session)


CommentRepoDep = Annotated[CommentRepository, Depends(get_comment_repo)]


def get_user_service(user_repo: UserRepoDep, redis_client: RedisClient) -> UserService:
    return UserService(user_repo, redis_client)


UserServiceDep = Annotated[UserService, Depends(get_user_service)]


def get_auth_service(user_repo: UserRepoDep, redis_client: RedisClient) -> AuthService:
    return AuthService(user_repo, redis_client)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


def get_news_service(news_repo: NewsRepoDep, redis_client: RedisClient) -> NewsService:
    return NewsService(news_repo, redis_client)


NewsServiceDep = Annotated[NewsService, Depends(get_news_service)]


def get_comment_service(comment_repo: CommentRepoDep) -> CommentService:
    return CommentService(comment_repo)


CommentServiceDep = Annotated[CommentService, Depends(get_comment_service)]

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    user_service: UserServiceDep,
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_exception
    except (JWTError, ValidationError):
        raise credentials_exception
    
    user = await user_service.get_by_id(int(user_id))
    if user is None:
        raise credentials_exception
    return user


CurrentUserDep = Annotated[User, Depends(get_current_user)]


def require_role(required_roles: list[UserRole]):

    def role_checker(current_user: CurrentUserDep) -> User:
        if current_user.role not in required_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="The user does not have enough privileges",
            )
        return current_user
    
    return role_checker


async def get_news_for_update(news_id: int, current_user: CurrentUserDep, news_repo: NewsRepoDep) -> News:
    news = await news_repo.get_by_id(news_id)
    if not news:
        raise HTTPException(status_code=404, detail="News not found")

    if news.author_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Not enough permissions")
    
    return news


async def get_comment_for_update(
    comment_id: int,
    current_user: CurrentUserDep,
    comment_repo: CommentRepoDep,
) -> Comment:
    comment = await comment_repo.get_by_id(comment_id)
    if not comment:
        raise HTTPException(status_code=404, detail="Comment not found")
    
    if comment.author_id != current_user.id and current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to modify this comment",
        )
        
    return comment


async def get_user_for_update(
    user_id: int, current_user: CurrentUserDep, user_repo: UserRepoDep
) -> User:
    user_to_update = await user_repo.get_by_id(user_id)
    if not user_to_update:
        raise HTTPException(status_code=404, detail="User not found")
    if user_to_update.id != current_user.id and current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Not enough permissions")
    return user_to_update