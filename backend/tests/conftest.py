"""Shared pytest fixtures for backend unit and integration tests."""

import os
from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text

from app.core.config import get_settings
from app.core.db import dispose_engine, get_session_factory
from app.main import create_app


@pytest.fixture(scope="session", autouse=True)
def configure_test_env():
    """Route integration tests to TEST_DATABASE_URL."""
    settings = get_settings()
    os.environ["DATABASE_URL"] = settings.test_database_url
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
async def db_session() -> AsyncIterator:
    """Provide an async session bound to the test database."""
    factory = get_session_factory()
    async with factory() as session:
        yield session
    await dispose_engine()


@pytest.fixture
async def clean_db():
    """Truncate all application tables between integration tests."""
    factory = get_session_factory()
    async with factory() as session:
        await session.execute(
            text(
                "TRUNCATE TABLE usage_logs, messages, conversations, "
                "document_processing_jobs, document_chunks, documents, "
                "assistants, users, organizations RESTART IDENTITY CASCADE"
            )
        )
        await session.commit()
    await dispose_engine()


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    """Return an HTTPX AsyncClient wired to the FastAPI ASGI app."""
    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    await dispose_engine()
