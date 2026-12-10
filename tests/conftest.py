import os

import pytest
import pytest_asyncio
from dotenv import load_dotenv
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import create_async_engine
from sqlmodel import SQLModel

load_dotenv(".env.test", override=True)

if os.path.exists("/.dockerenv"):
    os.environ["DATABASE_URL"] = os.environ["DATABASE_URL"].replace(
        "@localhost:",
        "@db:",
    )

from app.models import Portfolio, PortfolioPosition
from app.main import app


@pytest_asyncio.fixture(scope="session", autouse=True)
async def clear_portfolio_test_database():
    """Clear and recreate portfolio_test_db for the entire test session."""
    engine = create_async_engine(os.environ["DATABASE_URL"])

    async with engine.begin() as connection:
        await connection.run_sync(SQLModel.metadata.drop_all)
        await connection.run_sync(SQLModel.metadata.create_all)

    yield

    async with engine.begin() as connection:
        await connection.run_sync(SQLModel.metadata.drop_all)

    await engine.dispose()


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as async_client:
        yield async_client