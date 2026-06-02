import numpy as np
from config import INTERVALS_PER_DAY


def compute_prediction_intervals(
    residuals: np.ndarray,
    forecast: np.ndarray,
    confidence_level: float = 0.95,
    horizon_intervals: int = 96,
) -> tuple[np.ndarray, np.ndarray]:
    alpha = 1 - confidence_level
    n_residuals = len(residuals)

    if n_residuals < INTERVALS_PER_DAY:
        std = np.std(residuals) if n_residuals > 0 else forecast.mean() * 0.03
        from scipy.stats import norm
        z = norm.ppf(1 - alpha / 2)
        half_width = z * std
        return forecast - half_width, forecast + half_width

    n_days = n_residuals // INTERVALS_PER_DAY
    residual_matrix = residuals[: n_days * INTERVALS_PER_DAY].reshape(n_days, INTERVALS_PER_DAY)

    lower_q = alpha / 2
    upper_q = 1 - alpha / 2
    lower_quantiles = np.percentile(residual_matrix, lower_q * 100, axis=0)
    upper_quantiles = np.percentile(residual_matrix, upper_q * 100, axis=0)

    n_forecast = len(forecast)
    lower_bounds = np.zeros(n_forecast)
    upper_bounds = np.zeros(n_forecast)

    for i in range(n_forecast):
        interval_of_day = i % INTERVALS_PER_DAY
        horizon_factor = 1.0 + 0.1 * np.sqrt(i / INTERVALS_PER_DAY)
        lower_bounds[i] = forecast[i] + lower_quantiles[interval_of_day] * horizon_factor
        upper_bounds[i] = forecast[i] + upper_quantiles[interval_of_day] * horizon_factor

    return lower_bounds, upper_bounds
