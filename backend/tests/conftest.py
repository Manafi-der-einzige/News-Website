import os
import shutil
import tempfile
import asyncio
import uuid
from typing import AsyncGenerator
import datetime
import sys
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
if parent_dir not in sys.path:
    sys.path.append(parent_dir)

import nest_asyncio

nest_asyncio.apply()

TEST_METRICS_DIR = tempfile.mkdtemp()
os.environ["PROMETHEUS_MULTIPROC_DIR"] = TEST_METRICS_DIR

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select, text
from sqlalchemy.engine import create_engine as create_sync_engine
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool
from fastapi import FastAPI
from fakeredis.aioredis import FakeRedis

from alembic import command
from alembic.config import Config

from app.core.config import settings
from app.db.cache import get_redis_client
from app.db.session import get_db_session
from app.main import app
from app.models.models import User
from app.schemas.role import UserRole
from app.core.security import hash_password


@pytest.fixture(scope="function")
def event_loop():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    yield loop
    loop.close()


engine_test = create_async_engine(settings.DATABASE_URL, poolclass=NullPool)
async_session_maker = async_sessionmaker(
    engine_test, class_=AsyncSession, expire_on_commit=False
)


@pytest_asyncio.fixture(scope="session", autouse=True)
async def apply_migrations():
    def run_migrations():
        config = Config("alembic.ini")
        command.upgrade(config, "head")
        
    loop = asyncio.get_event_loop()
    await loop.run_in_executor(None, run_migrations)
    
    engine = create_async_engine(settings.DATABASE_URL)
    
    async with engine.begin() as conn:
        await conn.execute(
            text("TRUNCATE TABLE users, news, comments RESTART IDENTITY CASCADE;")
        )
        
    async with engine.begin() as conn:
        admin_id = 100
        await conn.execute(
            text(
                """
                INSERT INTO users (id, name, email, hashed_password, role, registered_at)
                VALUES (:id, :name, :email, :password, :role, :reg_at)
                """
            ),
            {
                "id": admin_id,
                "name": "Admin User",
                "email": "admin@example.com",
                "password": hash_password("admin_password"),
                "role": "ADMIN",
                "reg_at": datetime.datetime.now(datetime.timezone.utc),
            },
        )
        
    yield
    
    await engine.dispose()
    if os.path.exists(TEST_METRICS_DIR):
        shutil.rmtree(TEST_METRICS_DIR, ignore_errors=True)

@pytest_asyncio.fixture(scope="function")
async def test_redis() -> AsyncGenerator[FakeRedis, None]:
    client = FakeRedis(decode_responses=True)
    await client.flushall()
    yield client
    await client.flushall()
    await client.aclose()


@pytest_asyncio.fixture(scope="function")
async def test_app(test_redis: FakeRedis) -> AsyncGenerator[FastAPI, None]:
    
    async def override_get_db_session():
        async with async_session_maker() as session:
            yield session
            
    async def override_get_redis_client():
        yield test_redis
        
    app.dependency_overrides[get_db_session] = override_get_db_session
    app.dependency_overrides[get_redis_client] = override_get_redis_client
    
    app.router.lifespan_context = None
    yield app
    
    app.dependency_overrides.clear()


@pytest_asyncio.fixture(scope="function")
async def client(test_app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


async def _setup_auth_client(app_instance: FastAPI, role: UserRole) -> AsyncClient:
    transport = ASGITransport(app=app_instance)
    client = AsyncClient(transport=transport, base_url="http://test")
    
    user_data = {
        "name": f"Test {role.value.capitalize()}",
        "email": f"{uuid.uuid4()}@test.com",
        "password": "password123",
    }
    
    reg_res = await client.post("/api/v1/auth/register", json=user_data)
    if reg_res.status_code != 201:
        await client.aclose()
        raise RuntimeError(f"Register failed: {reg_res.text}")
    
    user_id = reg_res.json()["id"]
    
    if role != UserRole.USER:
        async with async_session_maker() as session:
            result = await session.execute(
                select(User).where(User.id == user_id)
            )
            user_to_update = result.scalar_one()
            user_to_update.role = role
            await session.commit()
            async for redis_client in app_instance.dependency_overrides[
                get_redis_client
            ]():
                await redis_client.delete(f"user:{user_id}")
                
    login_res = await client.post(
        "/api/v1/auth/login",
        data={"username": user_data["email"], "password": user_data["password"]},
    )
    if login_res.status_code != 200:
        await client.aclose()
        raise RuntimeError(f"Login failed: {login_res.text}")
    
    tokens = login_res.json()
    client.headers["Authorization"] = f"Bearer {tokens['access_token']}"
    client.user_data = reg_res.json()
    client.refresh_token = tokens["refresh_token"]
    
    return client


@pytest_asyncio.fixture(scope="function")
async def user_client(test_app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    client = await _setup_auth_client(test_app, UserRole.USER)
    yield client
    await client.aclose()


@pytest_asyncio.fixture(scope="function")
async def author_client(test_app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    client = await _setup_auth_client(test_app, UserRole.VERIFIED_AUTHOR)
    yield client
    await client.aclose()


@pytest_asyncio.fixture(scope="function")
async def admin_client(test_app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    client = await _setup_auth_client(test_app, UserRole.ADMIN)
    yield client
    await client.aclose()