import pandas as pd
import pytest

from app.analytics import build_price_series, compute_token_analytics, filter_price_series


def make_history(prices: dict[str, float]) -> list[dict]:
    return [
        {
            "timestamp": 0,
            "date": date,
            "price": price,
        }
        for date, price in prices.items()
    ]


def test_price_series_is_daily_and_forward_filled():
    history = make_history(
        {
            "2026-01-01T00:00:00+00:00": 0.10,
            "2026-01-03T00:00:00+00:00": 0.20,
        }
    )

    prices = build_price_series(history)

    assert len(prices) == 3
    assert prices.loc["2026-01-01"] == 0.10
    assert prices.loc["2026-01-02"] == 0.10
    assert prices.loc["2026-01-03"] == 0.20


def test_total_return_is_correct():
    history = make_history(
        {
            "2026-01-01T00:00:00+00:00": 0.10,
            "2026-01-02T00:00:00+00:00": 0.20,
        }
    )

    prices = build_price_series(history)
    analytics = compute_token_analytics(prices)

    assert analytics["observations"] == 1
    assert analytics["total_return"] == pytest.approx(1.0)


def test_max_drawdown_uses_initial_value():
    history = make_history(
        {
            "2026-01-01T00:00:00+00:00": 0.10,
            "2026-01-02T00:00:00+00:00": 0.20,
            "2026-01-03T00:00:00+00:00": 0.10,
        }
    )

    prices = build_price_series(history)
    analytics = compute_token_analytics(prices)

    assert analytics["max_drawdown"] == pytest.approx(-0.5)


def test_empty_history_raises_error():
    with pytest.raises(ValueError):
        build_price_series([])

def test_filter_price_series_includes_end_date():
    history = make_history(
        {
            "2026-01-01T00:00:00+00:00": 0.10,
            "2026-01-02T00:00:00+00:00": 0.20,
            "2026-01-03T00:00:00+00:00": 0.30,
        }
    )

    prices = build_price_series(history)

    filtered = filter_price_series(
        prices=prices,
        start_date="2026-01-02",
        end_date="2026-01-03",
    )

    assert len(filtered) == 2
    assert filtered.index[0].date().isoformat() == "2026-01-02"
    assert filtered.index[-1].date().isoformat() == "2026-01-03"


def test_filter_price_series_raises_error_for_empty_range():
    history = make_history(
        {
            "2026-01-01T00:00:00+00:00": 0.10,
        }
    )

    prices = build_price_series(history)

    with pytest.raises(ValueError):
        filter_price_series(
            prices=prices,
            start_date="2026-02-01",
            end_date="2026-02-28",
        )


from app.analytics import compute_portfolio_returns


def test_single_asset_portfolio_has_same_dates_as_token():
    prices = pd.Series(
        [0.10, 0.20, 0.10],
        index=pd.to_datetime(
            [
                "2026-01-01",
                "2026-01-02",
                "2026-01-03",
            ]
        ).tz_localize("UTC"),
    )

    price_matrix = prices.to_frame(name="TOKEN_A")

    portfolio_returns = compute_portfolio_returns(
        price_matrix=price_matrix,
        weights={"TOKEN_A": 1.0},
    )

    portfolio_value = pd.concat(
        [
            pd.Series(
                [1.0],
                index=[price_matrix.index[0]],
                name="portfolio_value",
            ),
            (1 + portfolio_returns).cumprod(),
        ]
    )

    portfolio_analytics = compute_token_analytics(portfolio_value)
    token_analytics = compute_token_analytics(prices)

    assert portfolio_analytics["start_date"] == token_analytics["start_date"]
    assert portfolio_analytics["end_date"] == token_analytics["end_date"]
    assert portfolio_analytics["observations"] == token_analytics["observations"]
    assert portfolio_analytics["total_return"] == pytest.approx(
        token_analytics["total_return"]
    )
    assert portfolio_analytics["max_drawdown"] == pytest.approx(
        token_analytics["max_drawdown"]
    )