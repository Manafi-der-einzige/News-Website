from typing import List, Annotated
from fastapi import APIRouter, status, Depends, HTTPException
from app.schemas.user import UserCreate, UserResponse, UserUpdate
from app.models.models import User
from app.schemas.role import UserRole
from app.api.dependencies import (
    UserServiceDep,
    UserRepoDep,
    CurrentUserDep,
    require_role,
    get_user_for_update,
)

router = APIRouter(prefix="/users", tags=["users"])


@router.post("/", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(user_data: UserCreate, service: UserServiceDep):
    return await service.create_user(user_data)


@router.get("/", response_model=List[UserResponse])
async def get_all_users(
    user_repo: UserRepoDep,
    current_user: CurrentUserDep,
    skip: int = 0,
    limit: int = 100,
):
    return await user_repo.get_multi(skip=skip, limit=limit)


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: int, service: UserServiceDep, current_user: CurrentUserDep
):
    user = await service.get_by_id(user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.patch("/{user_id}", response_model=UserResponse)
async def update_user_partial(
    user_data: UserUpdate,
    service: UserServiceDep,
    user_to_update: Annotated[User, Depends(get_user_for_update)],
):
    return await service.update_user(user_to_update, user_data)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: int,
    service: UserServiceDep,
    admin_user: Annotated[User, Depends(require_role([UserRole.ADMIN]))],
):
    await service.delete_user(user_id)