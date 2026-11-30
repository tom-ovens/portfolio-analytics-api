from datetime import datetime, timezone
import numpy as np
import pandas as pd


def format_price_history(history: list[dict]) -> list[dict]:
    sorted_history = sorted(history, key=lambda point: point["t"])

    return [
        {
            "timestamp": point["t"],
            "date": datetime.fromtimestamp(
                point["t"],
                tz=timezone.utc,
            ).isoformat(),
            "price": float(point["p"]),
        }
        for point in sorted_history
    ]

def build_price_series(history: list[dict]) -> pd.Series:
    if not history:
        raise ValueError("Price history is empty")

    frame = pd.DataFrame(history)
    frame["date"] = pd.to_datetime(frame["date"], utc=True)

    frame = (
        frame
        .sort_values("date")
        .drop_duplicates(subset="date", keep="last")
        .set_index("date")
    )

    prices = frame["price"].astype(float)

    if (prices <= 0).any():
        raise ValueError("Prices must be strictly positive")

    daily_prices = (
        prices.resample("1D")
        .last()
        .ffill()
        .dropna()
    )

    return daily_prices


def compute_token_analytics(
    prices: pd.Series,
    risk_free_rate: float = 0.0,
    periods_per_year: int = 365,
) -> dict[str, float | int]:
    returns = prices.pct_change().dropna()

    if returns.empty:
        raise ValueError("Not enough price observations to compute returns")

    cumulative_value = (1 + returns).cumprod()
    cumulative_value = pd.concat(
        [
            pd.Series([1.0], index=[prices.index[0]]),
            cumulative_value,
        ]
    )    

    total_return = float(cumulative_value.iloc[-1] - 1)

    n_observations = len(returns)
    years = n_observations / periods_per_year

    annualized_return = float(
        (1 + total_return) ** (1 / years) - 1
    )

    daily_volatility = returns.std(ddof=1)
    annualized_volatility = float(
        daily_volatility * np.sqrt(periods_per_year)
    )

    daily_risk_free_rate = risk_free_rate / periods_per_year
    excess_returns = returns - daily_risk_free_rate

    excess_volatility = excess_returns.std(ddof=1)

    sharpe_ratio = (
        float(
            excess_returns.mean()
            / excess_volatility
            * np.sqrt(periods_per_year)
        )
        if pd.notna(excess_volatility) and excess_volatility > 0
        else None
    )

    running_peak = cumulative_value.cummax()
    drawdown = cumulative_value / running_peak - 1
    max_drawdown = float(drawdown.min())

    return {
        "observations": n_observations,
        "start_date": prices.index[0].date().isoformat(),
        "end_date": prices.index[-1].date().isoformat(),
        "start_price": float(prices.iloc[0]),
        "end_price": float(prices.iloc[-1]),
        "total_return": total_return,
        "annualized_return": annualized_return,
        "annualized_volatility": annualized_volatility,
        "sharpe_ratio": sharpe_ratio,
        "max_drawdown": max_drawdown,
    }


def filter_price_series(
    prices: pd.Series,
    start_date: str | None = None,
    end_date: str | None = None,
) -> pd.Series:
    filtered = prices

    if start_date is not None:
        filtered = filtered[filtered.index >= pd.Timestamp(start_date, tz="UTC")]

    if end_date is not None:
        filtered = filtered[
            filtered.index < pd.Timestamp(end_date, tz="UTC") + pd.Timedelta(days=1)
        ]

    if filtered.empty:
        raise ValueError("No price observations in the requested date range")

    return filtered

def compute_portfolio_returns(
    price_matrix: pd.DataFrame,
    weights: dict[str, float],
) -> pd.Series:
    missing_tokens = set(weights) - set(price_matrix.columns)

    if missing_tokens:
        raise ValueError(
            f"Missing price history for tokens: {sorted(missing_tokens)}"
        )

    ordered_prices = price_matrix[list(weights)]
    asset_returns = ordered_prices.pct_change().dropna()

    weight_vector = np.array(
        [weights[token_id] for token_id in ordered_prices.columns]
    )

    return asset_returns @ weight_vector


def build_price_matrix(
    histories: dict[str, list[dict]],
) -> pd.DataFrame:
    if not histories:
        raise ValueError("No price histories provided")

    series_by_token = {}

    for token_id, history in histories.items():
        formatted_history = format_price_history(history)
        series_by_token[token_id] = build_price_series(formatted_history)

    price_matrix = pd.concat(series_by_token, axis=1)
    price_matrix.columns = list(series_by_token.keys())

    return price_matrix.sort_index()