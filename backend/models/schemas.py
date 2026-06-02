from pydantic import BaseModel
from typing import Optional


class LoadPoint(BaseModel):
    timestamp: str
    load_mw: float


class DailyFactor(BaseModel):
    date: str
    temperature_high: Optional[float] = None
    temperature_low: Optional[float] = None
    temperature_avg: Optional[float] = None
    day_type: str = "workday"
    holiday_name: Optional[str] = None
    is_extreme_weather: bool = False
    extreme_weather_type: Optional[str] = None


class ForecastRequest(BaseModel):
    target_date: str
    horizon_hours: int = 24
    confidence_level: float = 0.95
    temperature_forecast: Optional[list[float]] = None


class ForecastPoint(BaseModel):
    timestamp: str
    predicted_mw: float
    lower_bound_mw: float
    upper_bound_mw: float
    actual_mw: Optional[float] = None


class ForecastResponse(BaseModel):
    forecast: list[ForecastPoint]
    method: str = "stl_composite"
    training_days: int = 90
    special_day: Optional[str] = None


class DispatchRequest(BaseModel):
    target_date: str
    use_forecast: bool = True
    load_profile_mw: Optional[list[float]] = None
    reserve_margin_pct: float = 5.0


class UnitSchedulePoint(BaseModel):
    timestamp: str
    output_mw: float
    marginal_cost: float


class UnitSchedule(BaseModel):
    unit_id: int
    unit_name: str
    unit_type: str
    intervals: list[UnitSchedulePoint]


class DispatchResponse(BaseModel):
    plan_id: int
    total_cost: float
    schedule: list[UnitSchedule]
    cost_by_unit: list[dict]


class ErrorMetrics(BaseModel):
    mape: float
    mae: float
    rmse: float
    period_start: str
    period_end: str


class FlaggedPeriod(BaseModel):
    timestamp: str
    mape: float
    actual_mw: float
    predicted_mw: float
    likely_cause: str
