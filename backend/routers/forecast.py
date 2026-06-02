from fastapi import APIRouter, Query
from datetime import datetime
from models.schemas import ForecastRequest
from services.forecasting.predictor import run_forecast
from database import get_connection

router = APIRouter(prefix="/api/forecast", tags=["forecast"])


@router.post("/run")
def execute_forecast(req: ForecastRequest):
    result = run_forecast(req.target_date, req.horizon_hours, req.confidence_level, req.temperature_forecast)
    if "error" in result:
        return result

    conn = get_connection()
    now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    for point in result["forecast"]:
        actual_row = conn.execute(
            "SELECT load_mw FROM load_history WHERE timestamp = ?",
            (point["timestamp"],),
        ).fetchone()
        actual = actual_row["load_mw"] if actual_row else None

        conn.execute(
            """INSERT OR REPLACE INTO forecast_results
               (created_at, target_timestamp, predicted_load_mw, lower_bound_mw, upper_bound_mw, actual_load_mw, method)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (now, point["timestamp"], point["predicted_mw"], point["lower_bound_mw"], point["upper_bound_mw"], actual, result["method"]),
        )
    conn.commit()
    conn.close()

    return result


@router.get("/results")
def get_results(start: str = Query(...), end: str = Query(...)):
    conn = get_connection()
    rows = conn.execute(
        """SELECT target_timestamp, predicted_load_mw, lower_bound_mw, upper_bound_mw, actual_load_mw
           FROM forecast_results
           WHERE target_timestamp >= ? AND target_timestamp <= ?
           ORDER BY target_timestamp""",
        (start + "T00:00:00", end + "T23:59:59"),
    ).fetchall()
    conn.close()

    return [
        {
            "timestamp": r["target_timestamp"],
            "predicted_mw": r["predicted_load_mw"],
            "lower_bound_mw": r["lower_bound_mw"],
            "upper_bound_mw": r["upper_bound_mw"],
            "actual_mw": r["actual_load_mw"],
        }
        for r in rows
    ]


@router.get("/comparison")
def get_comparison(date: str = Query(...)):
    conn = get_connection()
    forecast_rows = conn.execute(
        """SELECT target_timestamp, predicted_load_mw, lower_bound_mw, upper_bound_mw
           FROM forecast_results
           WHERE target_timestamp >= ? AND target_timestamp < ?
           ORDER BY target_timestamp""",
        (date + "T00:00:00", date + "T23:59:59"),
    ).fetchall()

    actual_rows = conn.execute(
        "SELECT timestamp, load_mw FROM load_history WHERE timestamp >= ? AND timestamp < ? ORDER BY timestamp",
        (date + "T00:00:00", date + "T23:59:59"),
    ).fetchall()
    conn.close()

    actual_map = {r["timestamp"]: r["load_mw"] for r in actual_rows}

    return [
        {
            "timestamp": r["target_timestamp"],
            "predicted_mw": r["predicted_load_mw"],
            "lower_bound_mw": r["lower_bound_mw"],
            "upper_bound_mw": r["upper_bound_mw"],
            "actual_mw": actual_map.get(r["target_timestamp"]),
        }
        for r in forecast_rows
    ]


@router.get("/historical-temperature")
def get_historical_temperature(date: str = Query(...)):
    """获取历史同期(上周同一天)温度作为预测填充"""
    from datetime import datetime, timedelta
    target = datetime.strptime(date, "%Y-%m-%d")
    ref_date = target - timedelta(days=7)
    conn = get_connection()
    rows = conn.execute(
        "SELECT timestamp, temperature FROM hourly_temperature WHERE timestamp >= ? AND timestamp < ? ORDER BY timestamp",
        (ref_date.strftime("%Y-%m-%dT%H:00:00"), (ref_date + timedelta(hours=24)).strftime("%Y-%m-%dT%H:00:00")),
    ).fetchall()

    factor = conn.execute(
        "SELECT temperature_high, temperature_low, temperature_avg FROM daily_factors WHERE date = ?",
        (ref_date.strftime("%Y-%m-%d"),),
    ).fetchone()
    conn.close()

    hourly = [{"hour": i, "temperature": None} for i in range(24)]
    for r in rows:
        h = int(r["timestamp"][11:13])
        hourly[h]["temperature"] = round(r["temperature"], 1)

    return {
        "ref_date": ref_date.strftime("%Y-%m-%d"),
        "hourly": hourly,
        "summary": {
            "high": round(factor["temperature_high"], 1) if factor else None,
            "low": round(factor["temperature_low"], 1) if factor else None,
            "avg": round(factor["temperature_avg"], 1) if factor else None,
        }
    }

