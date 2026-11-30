import httpx
import json


GAMMA_URL = "https://gamma-api.polymarket.com"
CLOB_URL = "https://clob.polymarket.com"


HEADERS = {
    "Accept": "application/json",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/126.0 Safari/537.36"
    ),
}


async def fetch_markets(limit: int = 5) -> list[dict]:
    async with httpx.AsyncClient(timeout=20.0, headers=HEADERS) as client:
        response = await client.get(
            f"{GAMMA_URL}/markets",
            params={
                "limit": limit,
                "closed": "false",
            },
        )
        response.raise_for_status()
        return response.json()

async def fetch_market_by_slug(slug: str) -> dict | None:
    async with httpx.AsyncClient(timeout=20.0, headers=HEADERS) as client:
        response = await client.get(
            f"{GAMMA_URL}/markets",
            params={
                "slug": slug,
            },
        )
        response.raise_for_status()
        markets = response.json()

        if not markets:
            return None

        return markets[0]

async def search_markets(query: str, limit: int = 5) -> list[dict]:
    async with httpx.AsyncClient(timeout=20.0, headers=HEADERS) as client:
        response = await client.get(
            f"{GAMMA_URL}/public-search",
            params={
                "q": query,
                "limit_per_type": limit,
                "events_status": "active",
            },
        )
        response.raise_for_status()
        data = response.json()

    markets = []

    for event in data.get("events", []):
        for market in event.get("markets", []):
            markets.append(market)

    return markets[:limit]

def parse_market(market: dict) -> dict:
    outcomes = json.loads(market.get("outcomes", "[]"))
    outcome_prices = json.loads(market.get("outcomePrices", "[]"))
    token_ids = json.loads(market.get("clobTokenIds", "[]"))

    outcomes_list = []

    for i, outcome in enumerate(outcomes):
        outcomes_list.append(
            {
                "outcome": outcome,
                "price": float(outcome_prices[i]) if i < len(outcome_prices) else None,
                "token_id": token_ids[i] if i < len(token_ids) else None,
            }
        )

    return {
        "id": market.get("id"),
        "question": market.get("question"),
        "slug": market.get("slug"),
        "outcomes": outcomes_list,
    }


async def get_price_history(
    token_id: str,
    interval: str = "max",
    fidelity: int = 1440,
) -> list[dict]:
    async with httpx.AsyncClient(timeout=30.0, headers=HEADERS) as client:
        response = await client.get(
            f"{CLOB_URL}/prices-history",
            params={
                "market": token_id,
                "interval": interval,
                "fidelity": fidelity,
            },
        )
        response.raise_for_status()

        data = response.json()
        return data.get("history", [])

from app.polymarket import fetch_market_by_slug, parse_market


class MarketOutcomeNotFound(ValueError):
    pass


async def resolve_market_outcome(
    market_slug: str,
    outcome: str,
) -> str:
    market = await fetch_market_by_slug(slug=market_slug)

    if market is None:
        raise MarketOutcomeNotFound(f"Market '{market_slug}' not found")

    parsed_market = parse_market(market)

    selected_outcome = next(
        (
            outcome_data
            for outcome_data in parsed_market["outcomes"]
            if outcome_data["outcome"].lower() == outcome.lower()
        ),
        None,
    )

    if selected_outcome is None or selected_outcome["token_id"] is None:
        raise MarketOutcomeNotFound(
            f"Outcome '{outcome}' not found for market '{market_slug}'"
        )

    return selected_outcome["token_id"]