from fastapi import APIRouter, Query
from database import get_connection

router = APIRouter(prefix="/api/load", tags=["load"])


@router.get("/history")
def get_history(start: str = Query(...), end: str = Query(...)):
    conn = get_connection()
    rows = conn.execute(
        "SELECT timestamp, load_mw FROM load_history WHERE timestamp >= ? AND timestamp <= ? ORDER BY timestamp",
        (start + "T00:00:00" if "T" not in start else start, end + "T23:59:59" if "T" not in end else end),
    ).fetchall()
    conn.close()
    return [{"timestamp": r["timestamp"], "load_mw": r["load_mw"]} for r in rows]


@router.get("/latest")
def get_latest():
    conn = get_connection()
    row = conn.execute("SELECT timestamp, load_mw FROM load_history ORDER BY timestamp DESC LIMIT 1").fetchone()
    conn.close()
    if row:
        return {"timestamp": row["timestamp"], "load_mw": row["load_mw"]}
    return {"timestamp": None, "load_mw": None}


@router.get("/daily-summary")
def get_daily_summary(date: str = Query(...)):
    conn = get_connection()
    rows = conn.execute(
        "SELECT load_mw FROM load_history WHERE timestamp >= ? AND timestamp < ?",
        (date + "T00:00:00", date + "T23:59:59"),
    ).fetchall()
    conn.close()

    if not rows:
        return {"date": date, "peak": 0, "valley": 0, "average": 0}

    loads = [r["load_mw"] for r in rows]
    return {
        "date": date,
        "peak": round(max(loads), 1),
        "valley": round(min(loads), 1),
        "average": round(sum(loads) / len(loads), 1),
        "count": len(loads),
    }
