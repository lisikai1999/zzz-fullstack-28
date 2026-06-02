import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from database import init_db
from seed.generate_data import generate_demo_data
from routers import load_data, forecast, dispatch, error_analysis


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="电力负荷预测与调度优化系统", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(load_data.router)
app.include_router(forecast.router)
app.include_router(dispatch.router)
app.include_router(error_analysis.router)


@app.post("/api/system/seed")
def seed_data():
    generate_demo_data()
    return {"status": "ok", "message": "Demo data generated successfully"}


@app.get("/api/system/status")
def system_status():
    from database import get_connection
    conn = get_connection()
    load_count = conn.execute("SELECT COUNT(*) as c FROM load_history").fetchone()["c"]
    factor_count = conn.execute("SELECT COUNT(*) as c FROM daily_factors").fetchone()["c"]
    unit_count = conn.execute("SELECT COUNT(*) as c FROM generation_units").fetchone()["c"]
    forecast_count = conn.execute("SELECT COUNT(*) as c FROM forecast_results").fetchone()["c"]
    conn.close()
    return {
        "status": "running",
        "data": {
            "load_history_points": load_count,
            "daily_factors": factor_count,
            "generation_units": unit_count,
            "forecast_results": forecast_count,
        },
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
