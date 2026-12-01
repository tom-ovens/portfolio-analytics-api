import pytest

from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest.mark.asyncio
async def test_backtest_portfolio():
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://test",
    ) as client:
        portfolio_payload = {
            "name": "Backtest Test Portfolio",
            "positions": [
                {
                    "market_slug": "xi-jinping-out-before-2027",
                    "outcome": "No",
                    "weight": 1.0,
                }
            ],
        }

        create_response = await client.post(
            "/portfolios",
            json=portfolio_payload,
        )

        assert create_response.status_code == 201

        portfolio_id = create_response.json()["id"]

        backtest_payload = {
            "start_date": "2025-07-03",
            "end_date": "2026-11-30",
            "risk_free_rate": 0.04,
        }

        backtest_response = await client.post(
            f"/portfolios/{portfolio_id}/backtests",
            json=backtest_payload,
        )

        assert backtest_response.status_code == 200

        data = backtest_response.json()

        assert "total_return" in data
        assert "annualized_return" in data
        assert "annualized_volatility" in data
        assert "sharpe_ratio" in data
        assert "max_drawdown" in data