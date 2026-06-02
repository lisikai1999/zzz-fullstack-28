import numpy as np
from scipy.optimize import linprog
from database import get_connection
from config import INTERVALS_PER_DAY


def optimize_dispatch(target_date: str, load_profile: list[float], reserve_margin_pct: float = 5.0) -> dict:
    conn = get_connection()
    units = conn.execute("SELECT * FROM generation_units ORDER BY priority_order").fetchall()
    conn.close()

    if not units:
        return {"error": "No generation units configured"}

    n_units = len(units)
    n_intervals = len(load_profile)
    n_segments = 5

    unit_data = []
    for u in units:
        pmin = u["capacity_min_mw"]
        pmax = u["capacity_max_mw"]
        segment_width = (pmax - pmin) / n_segments if pmax > pmin else 0
        segments = []
        for s in range(n_segments):
            p_mid = pmin + segment_width * (s + 0.5)
            marginal_cost = 2 * u["cost_a"] * p_mid + u["cost_b"]
            segments.append({"width": segment_width, "cost": marginal_cost})
        unit_data.append({
            "id": u["id"],
            "name": u["name"],
            "type": u["unit_type"],
            "pmin": pmin,
            "pmax": pmax,
            "ramp_up": u["ramp_up_rate"],
            "ramp_down": u["ramp_down_rate"],
            "cost_a": u["cost_a"],
            "cost_b": u["cost_b"],
            "cost_c": u["cost_c"],
            "segments": segments,
        })

    n_vars = n_units * n_segments * n_intervals
    c = np.zeros(n_vars)
    for t in range(n_intervals):
        for i, ud in enumerate(unit_data):
            for s, seg in enumerate(ud["segments"]):
                var_idx = t * (n_units * n_segments) + i * n_segments + s
                c[var_idx] = seg["cost"]

    A_eq = np.zeros((n_intervals, n_vars))
    b_eq = np.array(load_profile) * (1 + reserve_margin_pct / 100)

    for t in range(n_intervals):
        for i in range(n_units):
            for s in range(n_segments):
                var_idx = t * (n_units * n_segments) + i * n_segments + s
                A_eq[t, var_idx] = unit_data[i]["segments"][s]["width"]

    bounds = []
    for t in range(n_intervals):
        for i in range(n_units):
            for s in range(n_segments):
                bounds.append((0, 1))

    A_ub_rows = []
    b_ub_rows = []

    for t in range(1, n_intervals):
        for i, ud in enumerate(unit_data):
            row_up = np.zeros(n_vars)
            row_down = np.zeros(n_vars)
            for s in range(n_segments):
                curr_idx = t * (n_units * n_segments) + i * n_segments + s
                prev_idx = (t - 1) * (n_units * n_segments) + i * n_segments + s
                width = ud["segments"][s]["width"]
                row_up[curr_idx] = width
                row_up[prev_idx] = -width
                row_down[prev_idx] = width
                row_down[curr_idx] = -width
            A_ub_rows.append(row_up)
            b_ub_rows.append(ud["ramp_up"])
            A_ub_rows.append(row_down)
            b_ub_rows.append(ud["ramp_down"])

    A_ub = np.array(A_ub_rows) if A_ub_rows else None
    b_ub = np.array(b_ub_rows) if b_ub_rows else None

    try:
        result = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=bounds, method="highs")

        if not result.success:
            return _fallback_merit_order(unit_data, load_profile, n_intervals, target_date)

        schedule = _extract_schedule(result.x, unit_data, n_intervals, n_segments, target_date)
        return schedule

    except Exception:
        return _fallback_merit_order(unit_data, load_profile, n_intervals)


def _fallback_merit_order(unit_data: list, load_profile: list, n_intervals: int, target_date: str = "2026-06-02") -> dict:
    from datetime import datetime, timedelta
    schedule = {ud["id"]: [] for ud in unit_data}
    total_cost = 0.0

    prev_output = {ud["id"]: ud["pmin"] for ud in unit_data}

    for t in range(n_intervals):
        demand = load_profile[t]
        remaining = demand

        sorted_units = sorted(unit_data, key=lambda u: 2 * u["cost_a"] * (u["pmin"] + u["pmax"]) / 2 + u["cost_b"])

        interval_output = {}
        for ud in sorted_units:
            pmin = ud["pmin"]
            pmax = ud["pmax"]

            max_ramp_up = prev_output[ud["id"]] + ud["ramp_up"]
            max_ramp_down = prev_output[ud["id"]] - ud["ramp_down"]

            effective_max = min(pmax, max_ramp_up)
            effective_min = max(pmin, max_ramp_down) if pmin > 0 else max(0, max_ramp_down)

            output = min(effective_max, max(effective_min, remaining))
            output = max(output, effective_min)

            interval_output[ud["id"]] = output
            remaining -= output
            remaining = max(0, remaining)

            cost = ud["cost_a"] * output ** 2 + ud["cost_b"] * output + ud["cost_c"]
            total_cost += cost
            marginal = 2 * ud["cost_a"] * output + ud["cost_b"]

            ts = datetime.strptime(target_date, "%Y-%m-%d") + timedelta(minutes=t * 15)
            schedule[ud["id"]].append({
                "timestamp": ts.strftime("%Y-%m-%dT%H:%M:%S"),
                "output_mw": round(output, 1),
                "marginal_cost": round(marginal, 2),
            })

        for uid, out in interval_output.items():
            prev_output[uid] = out

    return {
        "total_cost": round(total_cost, 2),
        "unit_schedules": [
            {"unit_id": ud["id"], "unit_name": ud["name"], "unit_type": ud["type"], "intervals": schedule[ud["id"]]}
            for ud in unit_data
        ],
    }


def _extract_schedule(x: np.ndarray, unit_data: list, n_intervals: int, n_segments: int, target_date: str) -> dict:
    from datetime import datetime, timedelta

    target = datetime.strptime(target_date, "%Y-%m-%d")
    n_units = len(unit_data)
    total_cost = 0.0

    unit_schedules = []
    for i, ud in enumerate(unit_data):
        intervals = []
        for t in range(n_intervals):
            output = ud["pmin"]
            for s in range(n_segments):
                var_idx = t * (n_units * n_segments) + i * n_segments + s
                output += x[var_idx] * ud["segments"][s]["width"]

            cost = ud["cost_a"] * output ** 2 + ud["cost_b"] * output + ud["cost_c"]
            total_cost += cost
            marginal = 2 * ud["cost_a"] * output + ud["cost_b"]

            ts = target + timedelta(minutes=t * 15)
            intervals.append({
                "timestamp": ts.strftime("%Y-%m-%dT%H:%M:%S"),
                "output_mw": round(output, 1),
                "marginal_cost": round(marginal, 2),
            })
        unit_schedules.append({
            "unit_id": ud["id"],
            "unit_name": ud["name"],
            "unit_type": ud["type"],
            "intervals": intervals,
        })

    return {"total_cost": round(total_cost, 2), "unit_schedules": unit_schedules}
