import numpy as np
from datetime import datetime, timedelta
from database import get_connection


def generate_demo_data():
    conn = get_connection()
    conn.executescript("""
        DELETE FROM dispatch_schedule;
        DELETE FROM dispatch_plans;
        DELETE FROM forecast_results;
        DELETE FROM load_history;
        DELETE FROM daily_factors;
        DELETE FROM hourly_temperature;
        DELETE FROM generation_units;
    """)

    _seed_units(conn)
    _seed_load_and_factors(conn)
    conn.close()


def _seed_units(conn):
    units = [
        ("核电机组", "nuclear", 900, 1000, 5, 5, 0.001, 5.0, 2000, 1),
        ("水电机组A", "hydro", 0, 800, 120, 120, 0.001, 8.0, 100, 2),
        ("煤电机组A", "coal", 200, 600, 30, 30, 0.004, 20.0, 500, 3),
        ("煤电机组B", "coal", 150, 500, 25, 25, 0.005, 22.0, 450, 4),
        ("煤电机组C", "coal", 200, 550, 28, 28, 0.0045, 21.0, 480, 5),
        ("燃气机组A", "gas", 50, 400, 80, 80, 0.006, 35.0, 200, 6),
        ("燃气机组B", "gas", 50, 350, 75, 75, 0.007, 38.0, 180, 7),
        ("燃气机组C", "gas", 100, 450, 85, 85, 0.0055, 36.0, 220, 8),
    ]
    conn.executemany(
        "INSERT INTO generation_units (name,unit_type,capacity_min_mw,capacity_max_mw,ramp_up_rate,ramp_down_rate,cost_a,cost_b,cost_c,priority_order) VALUES (?,?,?,?,?,?,?,?,?,?)",
        units,
    )
    conn.commit()


def _seed_load_and_factors(conn):
    np.random.seed(42)
    end_date = datetime(2026, 6, 1)
    start_date = end_date - timedelta(days=90)
    n_days = 90

    holidays = {
        (end_date - timedelta(days=60)).strftime("%Y-%m-%d"): ("劳动节", 0.72),
        (end_date - timedelta(days=59)).strftime("%Y-%m-%d"): ("劳动节", 0.74),
        (end_date - timedelta(days=58)).strftime("%Y-%m-%d"): ("劳动节", 0.76),
        (end_date - timedelta(days=30)).strftime("%Y-%m-%d"): ("端午节", 0.78),
        (end_date - timedelta(days=29)).strftime("%Y-%m-%d"): ("端午节", 0.80),
    }

    extreme_days = set()
    extreme_days.add((end_date - timedelta(days=15)).strftime("%Y-%m-%d"))
    extreme_days.add((end_date - timedelta(days=14)).strftime("%Y-%m-%d"))
    extreme_days.add((end_date - timedelta(days=45)).strftime("%Y-%m-%d"))

    base_daily_profile = _generate_base_profile()

    load_rows = []
    factor_rows = []
    temp_rows = []

    for day_idx in range(n_days):
        current_date = start_date + timedelta(days=day_idx)
        date_str = current_date.strftime("%Y-%m-%d")
        dow = current_date.weekday()

        season_progress = day_idx / n_days
        base_temp = 18 + 15 * season_progress
        temp_high = base_temp + 4 + np.random.normal(0, 1.5)
        temp_low = base_temp - 4 + np.random.normal(0, 1.5)
        temp_avg = (temp_high + temp_low) / 2

        is_extreme = date_str in extreme_days
        if is_extreme:
            temp_high += 8
            temp_avg += 6
            temp_low += 4

        if date_str in holidays:
            day_type = "holiday"
            holiday_name = holidays[date_str][0]
        elif dow >= 5:
            day_type = "weekend"
            holiday_name = None
        else:
            day_type = "workday"
            holiday_name = None

        factor_rows.append((
            date_str, temp_high, temp_low, temp_avg, day_type,
            holiday_name, 1 if is_extreme else 0,
            "heatwave" if is_extreme else None,
        ))

        for hour in range(24):
            hour_temp = temp_avg + (temp_high - temp_low) / 2 * np.sin(
                2 * np.pi * (hour - 6) / 24
            )
            ts = current_date + timedelta(hours=hour)
            temp_rows.append((ts.strftime("%Y-%m-%dT%H:00:00"), hour_temp))

        trend = 1.0 + 0.0005 * day_idx
        weekly_factor = 0.88 if dow >= 5 else 1.0

        holiday_factor = 1.0
        if date_str in holidays:
            holiday_factor = holidays[date_str][1]

        cdd = max(0, temp_avg - 24)
        temp_load_add = 30 * cdd ** 1.3

        for interval in range(96):
            ts = current_date + timedelta(minutes=interval * 15)
            base_load = base_daily_profile[interval]
            load = base_load * trend * weekly_factor * holiday_factor
            load += temp_load_add
            load += np.random.normal(0, load * 0.015)
            load = max(load, 1000)
            load_rows.append((ts.strftime("%Y-%m-%dT%H:%M:%S"), round(load, 1)))

    conn.executemany(
        "INSERT OR REPLACE INTO load_history (timestamp, load_mw) VALUES (?, ?)",
        load_rows,
    )
    conn.executemany(
        "INSERT OR REPLACE INTO daily_factors (date, temperature_high, temperature_low, temperature_avg, day_type, holiday_name, is_extreme_weather, extreme_weather_type) VALUES (?,?,?,?,?,?,?,?)",
        factor_rows,
    )
    conn.executemany(
        "INSERT OR REPLACE INTO hourly_temperature (timestamp, temperature) VALUES (?, ?)",
        temp_rows,
    )
    conn.commit()


def _generate_base_profile():
    profile = np.zeros(96)
    for i in range(96):
        hour = i / 4.0
        if hour < 6:
            profile[i] = 3200 + 100 * np.sin(2 * np.pi * hour / 24)
        elif hour < 9:
            t = (hour - 6) / 3
            profile[i] = 3200 + 1600 * t
        elif hour < 12:
            profile[i] = 4800 + 200 * np.sin(np.pi * (hour - 9) / 3)
        elif hour < 17:
            t = (hour - 12) / 5
            profile[i] = 4800 + 700 * t
        elif hour < 21:
            t = (hour - 17) / 4
            profile[i] = 5500 - 1300 * t
        else:
            t = (hour - 21) / 3
            profile[i] = 4200 - 1000 * t
    return profile
