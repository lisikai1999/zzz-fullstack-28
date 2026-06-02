import numpy as np
from datetime import datetime, timedelta
from database import get_connection
from config import INTERVALS_PER_DAY, FORECAST_TRAINING_DAYS
from services.forecasting.decomposition import decompose, extrapolate_trend
from services.forecasting.temperature_model import TemperatureModel
from services.forecasting.holiday_effect import get_holiday_factor
from services.forecasting.intervals import compute_prediction_intervals


def run_forecast(target_date: str, horizon_hours: int = 24, confidence_level: float = 0.95, temperature_forecast: list[float] | None = None) -> dict:
    target = datetime.strptime(target_date, "%Y-%m-%d")
    horizon_intervals = horizon_hours * 4

    conn = get_connection()

    training_end = target
    training_start = training_end - timedelta(days=FORECAST_TRAINING_DAYS)
    rows = conn.execute(
        "SELECT timestamp, load_mw FROM load_history WHERE timestamp >= ? AND timestamp < ? ORDER BY timestamp",
        (training_start.strftime("%Y-%m-%dT%H:%M:%S"), training_end.strftime("%Y-%m-%dT%H:%M:%S")),
    ).fetchall()

    if len(rows) < INTERVALS_PER_DAY * 7:
        conn.close()
        return {"error": "Insufficient training data"}

    timestamps = [r["timestamp"] for r in rows]
    load_series = np.array([r["load_mw"] for r in rows])

    components = decompose(load_series, timestamps)
    trend_forecast = extrapolate_trend(components["trend"], horizon_intervals)
    daily_seasonal = components["daily"]
    weekly_factors = components["weekly"]

    if temperature_forecast and len(temperature_forecast) >= horizon_hours:
        target_temps = np.array([temperature_forecast[i // 4] for i in range(horizon_intervals)])
    else:
        target_temps = _get_temperature_forecast(conn, target, horizon_hours)

    temp_model = TemperatureModel()
    historical_temps = _get_historical_temperatures(conn, training_start, training_end, len(load_series))
    if len(historical_temps) > 0 and len(components["residual"]) > 0:
        min_len = min(len(historical_temps), len(components["residual"]))
        temp_model.fit(historical_temps[:min_len], components["residual"][:min_len])

    temp_adjustment = temp_model.predict(target_temps)

    target_factors = _get_target_factors(conn, target, horizon_hours)
    conn.close()

    forecast = np.zeros(horizon_intervals)
    target_dow = target.weekday()

    for i in range(horizon_intervals):
        interval_of_day = i % INTERVALS_PER_DAY
        day_offset = i // INTERVALS_PER_DAY
        dow = (target_dow + day_offset) % 7

        base = trend_forecast[i] + daily_seasonal[interval_of_day]
        base *= weekly_factors[dow]
        base += temp_adjustment[i] if i < len(temp_adjustment) else 0

        factor_key = (target + timedelta(days=day_offset)).strftime("%Y-%m-%d")
        holiday_factor = target_factors.get(factor_key, 1.0)
        base *= holiday_factor

        forecast[i] = max(base, 1000)

    lower_bounds, upper_bounds = compute_prediction_intervals(
        components["residual"], forecast, confidence_level, horizon_intervals
    )

    result_timestamps = []
    for i in range(horizon_intervals):
        ts = target + timedelta(minutes=i * 15)
        result_timestamps.append(ts.strftime("%Y-%m-%dT%H:%M:%S"))

    special_day = None
    for k, v in target_factors.items():
        if v != 1.0:
            special_day = k
            break

    return {
        "forecast": [
            {
                "timestamp": result_timestamps[i],
                "predicted_mw": round(forecast[i], 1),
                "lower_bound_mw": round(lower_bounds[i], 1),
                "upper_bound_mw": round(upper_bounds[i], 1),
            }
            for i in range(horizon_intervals)
        ],
        "method": "stl_composite",
        "training_days": FORECAST_TRAINING_DAYS,
        "special_day": special_day,
    }


def _get_temperature_forecast(conn, target: datetime, horizon_hours: int) -> np.ndarray:
    intervals = horizon_hours * 4
    temps = np.zeros(intervals)

    rows = conn.execute(
        "SELECT timestamp, temperature FROM hourly_temperature WHERE timestamp >= ? AND timestamp < ? ORDER BY timestamp",
        (target.strftime("%Y-%m-%dT%H:00:00"), (target + timedelta(hours=horizon_hours)).strftime("%Y-%m-%dT%H:00:00")),
    ).fetchall()

    if rows:
        hourly_temps = np.array([r["temperature"] for r in rows])
        for i in range(intervals):
            hour_idx = i // 4
            if hour_idx < len(hourly_temps):
                temps[i] = hourly_temps[hour_idx]
            elif len(hourly_temps) > 0:
                temps[i] = hourly_temps[-1]
    else:
        factor_row = conn.execute(
            "SELECT temperature_avg FROM daily_factors WHERE date = ?",
            (target.strftime("%Y-%m-%d"),),
        ).fetchone()
        if factor_row:
            temps[:] = factor_row["temperature_avg"]
        else:
            temps[:] = 25.0

    return temps


def _get_historical_temperatures(conn, start: datetime, end: datetime, expected_len: int) -> np.ndarray:
    rows = conn.execute(
        "SELECT temperature FROM hourly_temperature WHERE timestamp >= ? AND timestamp < ? ORDER BY timestamp",
        (start.strftime("%Y-%m-%dT%H:00:00"), end.strftime("%Y-%m-%dT%H:00:00")),
    ).fetchall()

    if not rows:
        return np.full(expected_len, 25.0)

    hourly = np.array([r["temperature"] for r in rows])
    result = np.repeat(hourly, 4)
    if len(result) < expected_len:
        result = np.concatenate([result, np.full(expected_len - len(result), result[-1])])
    return result[:expected_len]


def _get_target_factors(conn, target: datetime, horizon_hours: int) -> dict:
    n_days = (horizon_hours + 23) // 24
    factors = {}
    for d in range(n_days):
        date_str = (target + timedelta(days=d)).strftime("%Y-%m-%d")
        row = conn.execute(
            "SELECT holiday_name, is_extreme_weather, extreme_weather_type FROM daily_factors WHERE date = ?",
            (date_str,),
        ).fetchone()
        if row:
            factor = get_holiday_factor(row["holiday_name"], row["extreme_weather_type"])
            factors[date_str] = factor
        else:
            factors[date_str] = 1.0
    return factors
