from fastapi import APIRouter, Query
from services.error_monitoring.metrics import (
    compute_metrics,
    compute_hourly_errors,
    get_error_distribution,
    get_flagged_periods,
)

router = APIRouter(prefix="/api/errors", tags=["errors"])


@router.get("/metrics")
def get_metrics(start: str = Query(...), end: str = Query(...)):
    return compute_metrics(start, end)


@router.get("/by-hour")
def get_by_hour(start: str = Query(...), end: str = Query(...)):
    return compute_hourly_errors(start, end)


@router.get("/distribution")
def get_distribution(start: str = Query(...), end: str = Query(...)):
    return get_error_distribution(start, end)


@router.get("/flagged")
def get_flagged(start: str = Query(...), end: str = Query(...), threshold: float = Query(5.0)):
    return get_flagged_periods(start, end, threshold)
