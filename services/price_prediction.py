"""Transparent, small-sample price trend estimates from stored mandi history."""

from datetime import timedelta
from math import sqrt


MIN_HISTORY_DATES = 5


def estimate_price(daily_rows, horizon_days=7):
    """Fit ordinary least squares to daily mean modal prices.

    Expects rows with ``price_date`` (date) and ``average_price``. Returns None
    until there are enough distinct dates for a minimally useful trend.
    """
    if len(daily_rows) < MIN_HISTORY_DATES:
        return None

    first_day = daily_rows[0]["price_date"]
    xs = [(row["price_date"] - first_day).days for row in daily_rows]
    ys = [float(row["average_price"]) for row in daily_rows]
    count = len(xs)
    mean_x = sum(xs) / count
    mean_y = sum(ys) / count
    denominator = sum((x - mean_x) ** 2 for x in xs)
    if denominator == 0:
        return None

    slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / denominator
    intercept = mean_y - slope * mean_x
    latest_x = xs[-1]
    current = ys[-1]
    predicted = max(0.0, intercept + slope * (latest_x + horizon_days))

    residuals = [y - (intercept + slope * x) for x, y in zip(xs, ys)]
    rmse = sqrt(sum(value * value for value in residuals) / count)
    lower = max(0.0, predicted - rmse)
    upper = predicted + rmse
    change_percent = ((predicted - current) / current * 100) if current else 0.0
    if change_percent > 1.5:
        trend = "Rising"
    elif change_percent < -1.5:
        trend = "Falling"
    else:
        trend = "Stable"

    return {
        "current_price": current,
        "estimated_price": predicted,
        "lower_estimate": lower,
        "upper_estimate": upper,
        "trend": trend,
        "change_percent": change_percent,
        "history_dates": count,
        "last_price_date": daily_rows[-1]["price_date"],
        "forecast_date": daily_rows[-1]["price_date"] + timedelta(days=horizon_days),
        "horizon_days": horizon_days,
        "rmse": rmse,
    }
