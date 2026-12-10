import pytest

from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_api_is_running():
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        response = await client.get("/docs")

        assert response.status_code == 200

import os


def test_test_database_is_used():
    assert "portfolio_test_db" in os.getenv("DATABASE_URL")