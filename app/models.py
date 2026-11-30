from datetime import datetime, timezone

from sqlmodel import Field, Relationship, SQLModel


def utc_now():
    return datetime.now(timezone.utc)


class Portfolio(SQLModel, table=True):
    __tablename__ = "portfolios"

    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(min_length=1, max_length=255)
    created_at: datetime = Field(default_factory=utc_now)

    positions: list["PortfolioPosition"] = Relationship(
        back_populates="portfolio",
        cascade_delete=True,
    )


class PortfolioPosition(SQLModel, table=True):
    __tablename__ = "portfolio_positions"

    id: int | None = Field(default=None, primary_key=True)
    portfolio_id: int = Field(foreign_key="portfolios.id", ondelete="CASCADE")
    market_slug: str = Field(min_length=1, max_length=255)
    outcome: str = Field(min_length=1, max_length=64)
    weight: float = Field(gt=0, le=1)

    portfolio: Portfolio = Relationship(back_populates="positions")