import pytest

from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_create_portfolio():
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        payload = {
            "name": "Test Portfolio",
            "positions": [
                {
                    "market_slug": "xi-jinping-out-before-2027",
                    "outcome": "No",
                    "weight": 1.0,
                }
            ],
        }

        response = await client.post("/portfolios", json=payload)

        assert response.status_code == 201

        data = response.json()

        assert data["name"] == "Test Portfolio"
        assert len(data["positions"]) == 1
        assert data["positions"][0]["market_slug"] == "xi-jinping-out-before-2027"