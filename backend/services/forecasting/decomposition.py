import numpy as np
from config import INTERVALS_PER_DAY


def decompose(load_series: np.ndarray, timestamps: list[str]) -> dict:
    n = len(load_series)
    if n < INTERVALS_PER_DAY * 14:
        return {"trend": load_series.copy(), "daily": np.zeros(INTERVALS_PER_DAY), "weekly": np.ones(7), "residual": np.zeros(n)}

    window = INTERVALS_PER_DAY * 7
    trend = _moving_average(load_series, window)

    detrended = load_series - trend

    n_full_days = n // INTERVALS_PER_DAY
    daily_matrix = detrended[: n_full_days * INTERVALS_PER_DAY].reshape(n_full_days, INTERVALS_PER_DAY)
    daily_seasonal = np.median(daily_matrix, axis=0)

    daily_tiled = np.tile(daily_seasonal, n_full_days)
    if len(daily_tiled) < n:
        daily_tiled = np.concatenate([daily_tiled, daily_seasonal[: n - len(daily_tiled)]])

    after_daily = detrended - daily_tiled[:n]

    weekly_factors = np.ones(7)
    if n_full_days >= 14:
        day_sums = np.zeros((7, 0)).tolist()
        for d in range(n_full_days):
            dow = d % 7
            day_mean = np.mean(load_series[d * INTERVALS_PER_DAY: (d + 1) * INTERVALS_PER_DAY])
            day_sums[dow] = day_sums[dow] + [day_mean] if isinstance(day_sums[dow], list) else [day_mean]

        day_sums = [np.array(x) if isinstance(x, list) and len(x) > 0 else np.array([1.0]) for x in day_sums]
        overall_mean = np.mean(load_series)
        for dow in range(7):
            if len(day_sums[dow]) > 0:
                weekly_factors[dow] = np.median(day_sums[dow]) / overall_mean if overall_mean > 0 else 1.0

    residual = after_daily - np.mean(after_daily)

    return {
        "trend": trend,
        "daily": daily_seasonal,
        "weekly": weekly_factors,
        "residual": residual,
    }


def extrapolate_trend(trend: np.ndarray, steps_ahead: int) -> np.ndarray:
    n = len(trend)
    if n < 2:
        return np.full(steps_ahead, trend[-1] if n > 0 else 0)

    recent = trend[-INTERVALS_PER_DAY * 7:]
    x = np.arange(len(recent))
    slope, intercept = np.polyfit(x, recent, 1)

    future_x = np.arange(len(recent), len(recent) + steps_ahead)
    return slope * future_x + intercept


def _moving_average(data: np.ndarray, window: int) -> np.ndarray:
    if len(data) < window:
        return data.copy()

    cumsum = np.cumsum(data)
    cumsum = np.insert(cumsum, 0, 0)
    ma = (cumsum[window:] - cumsum[:-window]) / window

    pad_left = window // 2
    pad_right = len(data) - len(ma) - pad_left

    result = np.zeros(len(data))
    result[pad_left: pad_left + len(ma)] = ma

    if pad_left > 0:
        result[:pad_left] = ma[0]
    if pad_right > 0:
        result[-pad_right:] = ma[-1]

    return result
