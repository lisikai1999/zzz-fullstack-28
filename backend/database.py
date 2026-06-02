import sqlite3
from config import DB_PATH


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    conn = get_connection()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS load_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            load_mw REAL NOT NULL,
            UNIQUE(timestamp)
        );
        CREATE INDEX IF NOT EXISTS idx_load_timestamp ON load_history(timestamp);

        CREATE TABLE IF NOT EXISTS daily_factors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            temperature_high REAL,
            temperature_low REAL,
            temperature_avg REAL,
            day_type TEXT NOT NULL DEFAULT 'workday',
            holiday_name TEXT,
            is_extreme_weather INTEGER DEFAULT 0,
            extreme_weather_type TEXT,
            UNIQUE(date)
        );
        CREATE INDEX IF NOT EXISTS idx_factors_date ON daily_factors(date);

        CREATE TABLE IF NOT EXISTS hourly_temperature (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            temperature REAL NOT NULL,
            UNIQUE(timestamp)
        );

        CREATE TABLE IF NOT EXISTS generation_units (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            unit_type TEXT NOT NULL,
            capacity_min_mw REAL NOT NULL,
            capacity_max_mw REAL NOT NULL,
            ramp_up_rate REAL NOT NULL,
            ramp_down_rate REAL NOT NULL,
            cost_a REAL NOT NULL,
            cost_b REAL NOT NULL,
            cost_c REAL NOT NULL,
            priority_order INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS forecast_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            target_timestamp TEXT NOT NULL,
            predicted_load_mw REAL NOT NULL,
            lower_bound_mw REAL NOT NULL,
            upper_bound_mw REAL NOT NULL,
            actual_load_mw REAL,
            method TEXT DEFAULT 'stl_composite'
        );
        CREATE INDEX IF NOT EXISTS idx_forecast_target ON forecast_results(target_timestamp);

        CREATE TABLE IF NOT EXISTS dispatch_plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plan_date TEXT NOT NULL,
            created_at TEXT NOT NULL,
            total_cost REAL,
            status TEXT DEFAULT 'active'
        );

        CREATE TABLE IF NOT EXISTS dispatch_schedule (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plan_id INTEGER NOT NULL,
            unit_id INTEGER NOT NULL,
            timestamp TEXT NOT NULL,
            output_mw REAL NOT NULL,
            marginal_cost REAL,
            FOREIGN KEY (plan_id) REFERENCES dispatch_plans(id),
            FOREIGN KEY (unit_id) REFERENCES generation_units(id)
        );
        CREATE INDEX IF NOT EXISTS idx_schedule_plan ON dispatch_schedule(plan_id, timestamp);
    """)
    conn.close()
