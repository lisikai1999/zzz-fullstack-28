from fastapi import APIRouter, Query
from datetime import datetime
from models.schemas import DispatchRequest
from services.dispatch.optimizer import optimize_dispatch
from services.forecasting.predictor import run_forecast
from database import get_connection

router = APIRouter(prefix="/api/dispatch", tags=["dispatch"])


@router.get("/units")
def get_units():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM generation_units ORDER BY priority_order").fetchall()
    conn.close()
    return [dict(r) for r in rows]


@router.post("/optimize")
def run_optimization(req: DispatchRequest):
    if req.use_forecast and not req.load_profile_mw:
        forecast_result = run_forecast(req.target_date, 24, 0.95)
        if "error" in forecast_result:
            return forecast_result
        load_profile = [p["predicted_mw"] for p in forecast_result["forecast"]]
    else:
        load_profile = req.load_profile_mw or [4000.0] * 96

    result = optimize_dispatch(req.target_date, load_profile, req.reserve_margin_pct)
    if "error" in result:
        return result

    conn = get_connection()
    now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    cursor = conn.execute(
        "INSERT INTO dispatch_plans (plan_date, created_at, total_cost, status) VALUES (?, ?, ?, 'active')",
        (req.target_date, now, result["total_cost"]),
    )
    plan_id = cursor.lastrowid

    for unit_sched in result["unit_schedules"]:
        for interval in unit_sched["intervals"]:
            conn.execute(
                "INSERT INTO dispatch_schedule (plan_id, unit_id, timestamp, output_mw, marginal_cost) VALUES (?,?,?,?,?)",
                (plan_id, unit_sched["unit_id"], interval["timestamp"], interval["output_mw"], interval["marginal_cost"]),
            )
    conn.commit()
    conn.close()

    result["plan_id"] = plan_id
    return result


@router.get("/plans")
def get_plans(date: str = Query(None)):
    conn = get_connection()
    if date:
        rows = conn.execute("SELECT * FROM dispatch_plans WHERE plan_date = ? ORDER BY created_at DESC", (date,)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM dispatch_plans ORDER BY created_at DESC LIMIT 30").fetchall()
    conn.close()
    return [dict(r) for r in rows]


@router.get("/plans/{plan_id}")
def get_plan_detail(plan_id: int):
    conn = get_connection()
    plan = conn.execute("SELECT * FROM dispatch_plans WHERE id = ?", (plan_id,)).fetchone()
    if not plan:
        conn.close()
        return {"error": "Plan not found"}

    schedules = conn.execute(
        """SELECT ds.*, gu.name as unit_name, gu.unit_type
           FROM dispatch_schedule ds
           JOIN generation_units gu ON ds.unit_id = gu.id
           WHERE ds.plan_id = ?
           ORDER BY ds.unit_id, ds.timestamp""",
        (plan_id,),
    ).fetchall()
    conn.close()

    unit_map = {}
    for s in schedules:
        uid = s["unit_id"]
        if uid not in unit_map:
            unit_map[uid] = {"unit_id": uid, "unit_name": s["unit_name"], "unit_type": s["unit_type"], "intervals": []}
        unit_map[uid]["intervals"].append({
            "timestamp": s["timestamp"],
            "output_mw": s["output_mw"],
            "marginal_cost": s["marginal_cost"],
        })

    return {
        "plan_id": plan_id,
        "plan_date": plan["plan_date"],
        "total_cost": plan["total_cost"],
        "schedule": list(unit_map.values()),
    }


@router.get("/plans/{plan_id}/cost")
def get_plan_cost(plan_id: int):
    conn = get_connection()
    plan = conn.execute("SELECT * FROM dispatch_plans WHERE id = ?", (plan_id,)).fetchone()
    if not plan:
        conn.close()
        return {"error": "Plan not found"}

    rows = conn.execute(
        """SELECT ds.unit_id, ds.output_mw, gu.name as unit_name, gu.unit_type,
                  gu.cost_a, gu.cost_b, gu.cost_c
           FROM dispatch_schedule ds
           JOIN generation_units gu ON ds.unit_id = gu.id
           WHERE ds.plan_id = ?
           ORDER BY ds.unit_id, ds.timestamp""",
        (plan_id,),
    ).fetchall()
    conn.close()

    unit_costs = {}
    for r in rows:
        uid = r["unit_id"]
        if uid not in unit_costs:
            unit_costs[uid] = {"unit_name": r["unit_name"], "unit_type": r["unit_type"], "cost": 0.0, "total_output": 0.0, "intervals": 0}
        p = r["output_mw"]
        interval_cost = r["cost_a"] * p * p + r["cost_b"] * p + r["cost_c"]
        unit_costs[uid]["cost"] += interval_cost
        unit_costs[uid]["total_output"] += p
        unit_costs[uid]["intervals"] += 1

    cost_breakdown = []
    total_cost = 0
    total_output = 0
    for uid, data in unit_costs.items():
        total_cost += data["cost"]
        total_output += data["total_output"]
        n = data["intervals"] or 1
        cost_breakdown.append({
            "unit_id": uid,
            "unit_name": data["unit_name"],
            "unit_type": data["unit_type"],
            "total_cost": round(data["cost"], 2),
            "total_output_mwh": round(data["total_output"] * 0.25, 1),
            "avg_output_mw": round(data["total_output"] / n, 1),
        })

    for item in cost_breakdown:
        item["cost_pct"] = round(item["total_cost"] / total_cost * 100, 1) if total_cost > 0 else 0

    return {
        "plan_id": plan_id,
        "total_cost": round(total_cost, 2),
        "total_output_mwh": round(total_output * 0.25, 1),
        "avg_cost_per_mwh": round(total_cost / (total_output * 0.25), 2) if total_output > 0 else 0,
        "cost_by_unit": cost_breakdown,
    }


@router.get("/cost-trend")
def get_cost_trend(start: str = Query(...), end: str = Query(...)):
    conn = get_connection()
    rows = conn.execute(
        "SELECT plan_date, total_cost FROM dispatch_plans WHERE plan_date >= ? AND plan_date <= ? AND status = 'active' ORDER BY plan_date",
        (start, end),
    ).fetchall()
    conn.close()

    seen = {}
    for r in rows:
        seen[r["plan_date"]] = r["total_cost"]

    return [{"date": k, "cost": round(v, 2)} for k, v in seen.items()]
