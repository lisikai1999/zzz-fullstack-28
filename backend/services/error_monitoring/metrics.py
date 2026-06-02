import numpy as np
from database import get_connection


def compute_metrics(start_date: str, end_date: str) -> dict:
    conn = get_connection()
    rows = conn.execute(
        """SELECT f.target_timestamp, f.predicted_load_mw, l.load_mw as actual_mw
           FROM forecast_results f
           JOIN load_history l ON f.target_timestamp = l.timestamp
           WHERE f.target_timestamp >= ? AND f.target_timestamp <= ?
           ORDER BY f.target_timestamp""",
        (start_date + "T00:00:00", end_date + "T23:59:59"),
    ).fetchall()
    conn.close()

    if not rows:
        return {"mape": 0, "mae": 0, "rmse": 0, "n_points": 0}

    actuals = np.array([r["actual_mw"] for r in rows])
    predicted = np.array([r["predicted_load_mw"] for r in rows])

    errors = actuals - predicted
    abs_errors = np.abs(errors)
    pct_errors = abs_errors / np.maximum(actuals, 1) * 100

    return {
        "mape": round(float(np.mean(pct_errors)), 2),
        "mae": round(float(np.mean(abs_errors)), 1),
        "rmse": round(float(np.sqrt(np.mean(errors ** 2))), 1),
        "n_points": len(rows),
        "period_start": start_date,
        "period_end": end_date,
    }


def compute_hourly_errors(start_date: str, end_date: str) -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        """SELECT f.target_timestamp, f.predicted_load_mw, l.load_mw as actual_mw
           FROM forecast_results f
           JOIN load_history l ON f.target_timestamp = l.timestamp
           WHERE f.target_timestamp >= ? AND f.target_timestamp <= ?
           ORDER BY f.target_timestamp""",
        (start_date + "T00:00:00", end_date + "T23:59:59"),
    ).fetchall()
    conn.close()

    hourly_errors = {h: [] for h in range(24)}
    for r in rows:
        hour = int(r["target_timestamp"][11:13])
        actual = r["actual_mw"]
        predicted = r["predicted_load_mw"]
        if actual > 0:
            hourly_errors[hour].append(abs(actual - predicted) / actual * 100)

    result = []
    for h in range(24):
        errs = hourly_errors[h]
        result.append({
            "hour": h,
            "mape": round(float(np.mean(errs)), 2) if errs else 0,
            "count": len(errs),
        })
    return result


def get_error_distribution(start_date: str, end_date: str) -> dict:
    conn = get_connection()
    rows = conn.execute(
        """SELECT f.predicted_load_mw, l.load_mw as actual_mw
           FROM forecast_results f
           JOIN load_history l ON f.target_timestamp = l.timestamp
           WHERE f.target_timestamp >= ? AND f.target_timestamp <= ?""",
        (start_date + "T00:00:00", end_date + "T23:59:59"),
    ).fetchall()
    conn.close()

    if not rows:
        return {"bins": [], "counts": []}

    errors = [(r["actual_mw"] - r["predicted_load_mw"]) / r["actual_mw"] * 100 for r in rows if r["actual_mw"] > 0]
    if not errors:
        return {"bins": [], "counts": []}

    errors = np.array(errors)
    counts, bin_edges = np.histogram(errors, bins=20)
    bins = [(round(float(bin_edges[i]), 2), round(float(bin_edges[i + 1]), 2)) for i in range(len(counts))]

    return {"bins": bins, "counts": counts.tolist()}


def get_flagged_periods(start_date: str, end_date: str, threshold: float = 5.0) -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        """SELECT f.target_timestamp, f.predicted_load_mw, l.load_mw as actual_mw
           FROM forecast_results f
           JOIN load_history l ON f.target_timestamp = l.timestamp
           WHERE f.target_timestamp >= ? AND f.target_timestamp <= ?
           ORDER BY f.target_timestamp""",
        (start_date + "T00:00:00", end_date + "T23:59:59"),
    ).fetchall()

    flagged = []
    for r in rows:
        actual = r["actual_mw"]
        predicted = r["predicted_load_mw"]
        if actual > 0:
            mape = abs(actual - predicted) / actual * 100
            if mape > threshold:
                ts = r["target_timestamp"]
                date_str = ts[:10]
                factor_row = conn.execute(
                    "SELECT * FROM daily_factors WHERE date = ?", (date_str,)
                ).fetchone()

                cause = _analyze_cause(actual, predicted, factor_row, ts)
                flagged.append({
                    "timestamp": ts,
                    "mape": round(mape, 2),
                    "actual_mw": round(actual, 1),
                    "predicted_mw": round(predicted, 1),
                    "likely_cause": cause,
                })

    conn.close()
    return flagged[:50]


def _analyze_cause(actual: float, predicted: float, factor_row, timestamp: str) -> str:
    if factor_row is None:
        return "缺少当日因素数据"

    causes = []
    if factor_row["is_extreme_weather"]:
        causes.append(f"极端天气({factor_row['extreme_weather_type']})")
    if factor_row["holiday_name"]:
        causes.append(f"节假日({factor_row['holiday_name']})")
    if factor_row["temperature_avg"] and factor_row["temperature_avg"] > 35:
        causes.append("高温天气")
    if factor_row["temperature_avg"] and factor_row["temperature_avg"] < 5:
        causes.append("低温天气")

    hour = int(timestamp[11:13])
    if 7 <= hour <= 9 or 17 <= hour <= 19:
        causes.append("早晚高峰时段波动大")

    if actual > predicted:
        causes.append("实际负荷超预期")
    else:
        causes.append("实际负荷低于预期")

    return "；".join(causes) if causes else "未知原因"
