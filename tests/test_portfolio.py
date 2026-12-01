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
        assert data["positions"][0]["outcome"] == "No"
        assert data["positions"][0]["weight"] == 1.0


@pytest.mark.asyncio
async def test_get_portfolio():
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        payload = {
            "name": "Readable Portfolio",
            "positions": [
                {
                    "market_slug": "xi-jinping-out-before-2027",
                    "outcome": "No",
                    "weight": 1.0,
                }
            ],
        }

        create_response = await client.post("/portfolios", json=payload)

        assert create_response.status_code == 201

        portfolio_id = create_response.json()["id"]

        get_response = await client.get(f"/portfolios/{portfolio_id}")

        assert get_response.status_code == 200

        data = get_response.json()

        assert data["id"] == portfolio_id
        assert data["name"] == "Readable Portfolio"
        assert len(data["positions"]) == 1


@pytest.mark.asyncio
async def test_create_portfolio_with_invalid_weight():
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        payload = {
            "name": "Invalid Weight Portfolio",
            "positions": [
                {
                    "market_slug": "xi-jinping-out-before-2027",
                    "outcome": "No",
                    "weight": 1.5,
                }
            ],
        }

        response = await client.post("/portfolios", json=payload)

        assert response.status_code == 422