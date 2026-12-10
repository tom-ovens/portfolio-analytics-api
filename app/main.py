import httpx
from fastapi import FastAPI, HTTPException, Query, status
from datetime import date
import pandas as pd

from app.polymarket import fetch_markets, fetch_market_by_slug, search_markets, parse_market, get_price_history, resolve_market_outcome, MarketOutcomeNotFound
from app.analytics import build_price_matrix, compute_portfolio_returns, format_price_history, compute_token_analytics, build_price_series, filter_price_series

from app.portfolio_store import create_portfolio, get_portfolio, list_portfolios
from app.schemas import PortfolioBacktestRequest, PortfolioCreate, PortfolioResponse, TokenAnalyticsResponse

from typing import Annotated
from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_session

SessionDep = Annotated[AsyncSession, Depends(get_session)]

app = FastAPI(
    title="Portfolio Analytics API",
    description="Backtesting and analytics for Polymarket",
    version="0.1.0",
)


@app.get("/health")
def health_check():
    return {
        "status": "ok",
        "service": "portfolio-analytics-api",
        "version": "0.1.0",
    }


@app.get("/markets")
async def list_markets(
    query: str | None = Query(default=None, min_length=1),
    limit: int = Query(default=5, ge=1, le=100),
):
    try:
        if query:
            markets = await search_markets(query=query, limit=limit)
        else:
            markets = await fetch_markets(limit=limit)

    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=504,
            detail="Polymarket met trop de temps à répondre",
        ) from exc

    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Polymarket returned status {exc.response.status_code}",
        ) from exc

    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Network error: {type(exc).__name__}",
        ) from exc

    return [
        {
            "id": market.get("id"),
            "question": market.get("question"),
            "slug": market.get("slug"),
            "outcomes": market.get("outcomes"),
            "outcome_prices": market.get("outcomePrices"),
            "token_ids": market.get("clobTokenIds"),
        }
        for market in markets
    ]


@app.get("/markets/{slug}")
async def get_market(slug: str):
    try:
        market = await fetch_market_by_slug(slug=slug)
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=504,
            detail="Polymarket met trop de temps à répondre",
        ) from exc

    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Polymarket returned status {exc.response.status_code}",
        ) from exc

    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Network error: {type(exc).__name__}",
        ) from exc

    if market is None:
        raise HTTPException(
            status_code=404,
            detail=f"Market '{slug}' not found",
        )

    return parse_market(market)


@app.get("/markets/{slug}/prices")
async def get_market_prices(
    slug: str,
    outcome: str = Query(default="Yes"),
    interval: str = Query(default="1d"),
    fidelity: int = Query(default=1440, ge=1),
):
    try:
        markets = await search_markets(query=slug, limit=100)
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=504,
            detail="Polymarket met trop de temps à répondre",
        ) from exc

    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Polymarket returned status {exc.response.status_code}",
        ) from exc

    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Network error: {type(exc).__name__}",
        ) from exc

    market = next(
        (market for market in markets if market.get("slug") == slug),
        None,
    )

    if market is None:
        raise HTTPException(status_code=404, detail=f"Market '{slug}' not found")

    parsed = parse_market(market)

    selected = next(
        (
            outcome_data
            for outcome_data in parsed["outcomes"]
            if outcome_data["outcome"].lower() == outcome.lower()
        ),
        None,
    )

    if selected is None or selected["token_id"] is None:
        raise HTTPException(
            status_code=404,
            detail=f"Outcome '{outcome}' not found for market '{slug}'",
        )

    try:
        history = await get_price_history(
            token_id=selected["token_id"],
            interval=interval,
            fidelity=fidelity,
        )
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=504,
            detail="Polymarket met trop de temps à répondre",
        ) from exc

    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Polymarket returned status {exc.response.status_code}",
        ) from exc

    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Network error: {type(exc).__name__}",
        ) from exc

    formatted_history = format_price_history(history)

    return {
        "market_slug": slug,
        "outcome": selected["outcome"],
        "token_id": selected["token_id"],
        "interval": interval,
        "fidelity_minutes": fidelity,
        "count": len(formatted_history),
        "history": formatted_history,
    }


@app.get(
    "/markets/{slug}/analytics",
    response_model=TokenAnalyticsResponse,
)
async def get_market_analytics(
    slug: str,
    outcome: str = Query(default="Yes"),
    interval: str = Query(default="max"),
    fidelity: int = Query(default=1440, ge=1),
    risk_free_rate: float = Query(default=0.0, ge=0, le=1),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
):
    try:
        token_id = await resolve_market_outcome(
            market_slug=slug,
            outcome=outcome,
        )

        history = await get_price_history(
            token_id=token_id,
            interval=interval,
            fidelity=fidelity,
        )

        formatted_history = format_price_history(history)
        prices = build_price_series(formatted_history)

        filtered_prices = filter_price_series(
            prices=prices,
            start_date=start_date.isoformat() if start_date else None,
            end_date=end_date.isoformat() if end_date else None,
        )

        analytics = compute_token_analytics(
            prices=filtered_prices,
            risk_free_rate=risk_free_rate,
        )

    except MarketOutcomeNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Polymarket met trop de temps à répondre",
        ) from exc

    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Polymarket returned status {exc.response.status_code}",
        ) from exc

    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Network error: {type(exc).__name__}",
        ) from exc

    return {
        "market_slug": slug,
        "outcome": outcome,
        "token_id": token_id,
        "risk_free_rate": risk_free_rate,
        **analytics,
    }


@app.post(
    "/portfolios",
    response_model=PortfolioResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_new_portfolio(
    payload: PortfolioCreate,
    session: SessionDep,
):
    positions = [
        {
            "market_slug": position.market_slug,
            "outcome": position.outcome,
            "weight": position.weight,
        }
        for position in payload.positions
    ]

    portfolio = await create_portfolio(
        session=session,
        name=payload.name,
        positions=positions,
    )

    return portfolio


@app.get(
    "/portfolios",
    response_model=list[PortfolioResponse],
)
async def get_all_portfolios(
    session: SessionDep,
):
    portfolios = await list_portfolios(session=session)

    return portfolios


@app.get(
    "/portfolios/{portfolio_id}",
    response_model=PortfolioResponse,
)
async def get_single_portfolio(
    portfolio_id: int,
    session: SessionDep,
):
    portfolio = await get_portfolio(
        session=session,
        portfolio_id=portfolio_id,
    )

    if portfolio is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found",
        )

    return portfolio


@app.post("/portfolios/{portfolio_id}/backtests")
async def run_portfolio_backtest(
    portfolio_id: int,
    payload: PortfolioBacktestRequest,
    session: SessionDep,
):
    portfolio = await get_portfolio(
    session=session,
    portfolio_id=portfolio_id,
)

    if portfolio is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Portfolio not found",
        )

    weights: dict[str, float] = {}
    histories: dict[str, list[dict]] = {}

    try:
        for position in portfolio.positions:
            token_id = await resolve_market_outcome(
                market_slug=position.market_slug,
                outcome=position.outcome,
            )

            history = await get_price_history(
                token_id=token_id,
                interval="max",
                fidelity=1440,
            )

            weights[token_id] = position.weight
            histories[token_id] = history

        price_matrix = build_price_matrix(histories)

        filtered_prices = filter_price_series(
            prices=price_matrix,
            start_date=payload.start_date.isoformat(),
            end_date=payload.end_date.isoformat(),
        )

        portfolio_returns = compute_portfolio_returns(
            price_matrix=filtered_prices,
            weights=weights,
        )

        portfolio_value = pd.concat(
            [
                pd.Series(
                    [1.0],
                    index=[filtered_prices.index[0]],
                    name="portfolio_value",
                ),
                (1 + portfolio_returns).cumprod(),
            ]
        )

        analytics = compute_token_analytics(
            prices=portfolio_value,
            risk_free_rate=payload.risk_free_rate,
        )

    except MarketOutcomeNotFound as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Polymarket met trop de temps à répondre",
        ) from exc

    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Polymarket returned status {exc.response.status_code}",
        ) from exc

    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Network error: {type(exc).__name__}",
        ) from exc

    return {
        "portfolio_id": portfolio_id,
        "start_date": payload.start_date,
        "end_date": payload.end_date,
        "risk_free_rate": payload.risk_free_rate,
        **analytics,
        "portfolio_value": [
            {"date": str(index)[:10], "value": float(value)}
            for index, value in portfolio_value.items()
        ],
    }