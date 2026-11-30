from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from sqlmodel import select

from app.models import Portfolio, PortfolioPosition


async def create_portfolio(
    session: AsyncSession,
    name: str,
    positions,
    created_at=None,
) -> Portfolio:
    portfolio = Portfolio(
        name=name,
    )

    if created_at is not None:
        portfolio.created_at = created_at

    session.add(portfolio)
    await session.commit()
    await session.refresh(portfolio)

    for position_data in positions:
        position = PortfolioPosition(
            portfolio_id=portfolio.id,
            market_slug=position_data["market_slug"],
            outcome=position_data["outcome"],
            weight=position_data["weight"],
        )
        session.add(position)

    await session.commit()

    result = await session.execute(
        select(Portfolio)
        .where(Portfolio.id == portfolio.id)
        .options(selectinload(Portfolio.positions))
    )

    return result.scalar_one()


async def get_portfolio(
    session: AsyncSession,
    portfolio_id: int,
) -> Portfolio | None:
    statement = (
        select(Portfolio)
        .where(Portfolio.id == portfolio_id)
        .options(selectinload(Portfolio.positions))
    )

    result = await session.execute(statement)

    return result.scalar_one_or_none()


async def list_portfolios(
    session: AsyncSession,
) -> list[Portfolio]:
    statement = (
        select(Portfolio)
        .options(selectinload(Portfolio.positions))
        .order_by(Portfolio.id)
    )

    result = await session.execute(statement)

    return list(result.scalars().all())