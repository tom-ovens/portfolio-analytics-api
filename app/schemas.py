from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class TokenAnalyticsResponse(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    market_slug: str
    outcome: str
    token_id: str

    risk_free_rate: float

    observations: int = Field(ge=1)
    start_date: date
    end_date: date

    start_price: float = Field(gt=0, le=1)
    end_price: float = Field(gt=0, le=1)

    total_return: float
    annualized_return: float
    annualized_volatility: float = Field(ge=0)
    sharpe_ratio: float | None
    max_drawdown: float = Field(ge=-1, le=0)


class PortfolioPosition(BaseModel):
    market_slug: str = Field(min_length=1)
    outcome: str = Field(min_length=1)
    weight: float = Field(gt=0, le=1)


class PortfolioCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    positions: list[PortfolioPosition] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_weights(self):
        total_weight = sum(position.weight for position in self.positions)

        if abs(total_weight - 1.0) > 1e-6:
            raise ValueError("Position weights must sum to 1.0")

        return self


class PortfolioResponse(BaseModel):
    id: int
    name: str
    created_at: datetime
    positions: list[PortfolioPosition]


class PortfolioBacktestRequest(BaseModel):
    start_date: date
    end_date: date
    risk_free_rate: float = Field(default=0.0, ge=0, le=1)