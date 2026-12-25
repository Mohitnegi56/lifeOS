from collections.abc import Sequence


def forecast_monthly_spending(
    monthly_totals: Sequence[tuple[str, float]],
) -> dict[str, object]:
    history = list(monthly_totals[-6:])
    if not history:
        return {
            "forecast_month": None,
            "forecast_amount": None,
            "method": "insufficient_history",
            "history": [],
        }

    values = [max(0.0, float(amount)) for _, amount in history]
    if len(values) < 3:
        forecast = sum(values) / len(values)
        method = "recent_average"
    else:
        forecast = _linear_forecast(values)
        method = "linear_trend"

    return {
        "forecast_month": _next_month(history[-1][0]),
        "forecast_amount": round(max(0.0, forecast), 2),
        "method": method,
        "history": [
            {"month": month, "amount": round(max(0.0, float(amount)), 2)}
            for month, amount in history
        ],
    }


def evaluate_spending_forecast(
    monthly_totals: Sequence[tuple[str, float]],
) -> dict[str, object]:
    history = list(monthly_totals)
    if len(history) < 4:
        return {
            "available": False,
            "mae": None,
            "backtest_months": 0,
            "reason": "At least four months of spending history are needed.",
        }

    errors: list[float] = []
    for index in range(3, len(history)):
        training = history[max(0, index - 6):index]
        prediction = forecast_monthly_spending(training)["forecast_amount"]
        if prediction is not None:
            errors.append(abs(float(history[index][1]) - float(prediction)))

    return {
        "available": bool(errors),
        "mae": round(sum(errors) / len(errors), 2) if errors else None,
        "backtest_months": len(errors),
        "reason": None if errors else "No forecast backtests could be calculated.",
    }


def _linear_forecast(values: Sequence[float]) -> float:
    count = len(values)
    mean_x = (count - 1) / 2
    mean_y = sum(values) / count
    denominator = sum((index - mean_x) ** 2 for index in range(count))
    slope = sum(
        (index - mean_x) * (value - mean_y)
        for index, value in enumerate(values)
    ) / denominator
    return mean_y + slope * (count - mean_x)


def _next_month(month: str) -> str:
    year, month_number = (int(part) for part in month.split("-", maxsplit=1))
    if month_number == 12:
        return f"{year + 1:04d}-01"
    return f"{year:04d}-{month_number + 1:02d}"