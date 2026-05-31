import os
import asyncio
import datetime
import numpy as np
import psycopg2
from psycopg2.extras import Json
from fastapi import BackgroundTasks

# Re‑use the same DB connection (singleton) from router.py if possible
# For simplicity we open a new connection here
conn = psycopg2.connect(os.getenv('DB_URL'))
conn.autocommit = True

def _ensure_usage_table():
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS usage_logs (
                id SERIAL PRIMARY KEY,
                ts TIMESTAMPTZ DEFAULT NOW(),
                tokens INTEGER NOT NULL,
                feature TEXT
            );
            """
        )

def _ensure_forecast_table():
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS spend_forecast (
                id SERIAL PRIMARY KEY,
                forecast_date DATE NOT NULL,
                predicted_spend FLOAT NOT NULL,
                created_at TIMESTAMPTZ DEFAULT NOW()
            );
            """
        )

# API endpoint to log usage (called by gateway after each provider call)
async def log_usage(tokens: int, feature: str | None = None):
    _ensure_usage_table()
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO usage_logs (tokens, feature) VALUES (%s, %s)",
            (tokens, feature)
        )

# Simple linear regression forecast for the next N days
def _run_forecast(days: int = 30):
    _ensure_usage_table()
    with conn.cursor() as cur:
        # Aggregate daily token usage
        cur.execute(
            """
            SELECT DATE(ts) AS day, SUM(tokens) AS total_tokens
            FROM usage_logs
            GROUP BY day
            ORDER BY day;
            """
        )
        rows = cur.fetchall()
    if len(rows) < 2:
        return []  # Not enough data
    # Prepare X (day index) and y (tokens)
    X = np.arange(len(rows))
    y = np.array([r[1] for r in rows])
    # Linear regression (least squares)
    A = np.vstack([X, np.ones(len(X))]).T
    slope, intercept = np.linalg.lstsq(A, y, rcond=None)[0]
    # Generate predictions for future days
    forecasts = []
    last_day = rows[-1][0]
    for i in range(1, days + 1):
        future_idx = len(rows) - 1 + i
        pred_tokens = slope * future_idx + intercept
        # Convert token count to monetary spend using a simple average cost (e.g., $0.001 per 1k tokens)
        # Here we assume 1 token = $0.001/1000 = $0.000001 for illustration
        cost_per_token = 0.001 / 1000
        predicted_spend = max(pred_tokens, 0) * cost_per_token
        forecast_date = last_day + datetime.timedelta(days=i)
        forecasts.append((forecast_date, predicted_spend))
    return forecasts

# Store forecast results in DB
def _store_forecast(forecasts):
    _ensure_forecast_table()
    with conn.cursor() as cur:
        for fdate, amount in forecasts:
            cur.execute(
                "INSERT INTO spend_forecast (forecast_date, predicted_spend) VALUES (%s, %s)",
                (fdate, amount)
            )

# Background task that runs weekly (Sunday) at 02:00 UTC
async def weekly_forecast_task(background: BackgroundTasks):
    # Simple sleep‑until‑next‑Sunday logic (run once per app start for demo)
    # In production you would use APScheduler or a cron job.
    now = datetime.datetime.utcnow()
    # Find next Sunday 02:00 UTC
    days_ahead = (6 - now.weekday()) % 7  # Sunday = 6
    next_run = (now + datetime.timedelta(days=days_ahead)).replace(hour=2, minute=0, second=0, microsecond=0)
    wait_seconds = (next_run - now).total_seconds()
    if wait_seconds > 0:
        await asyncio.sleep(wait_seconds)
    # Run forecast
    forecasts = _run_forecast(days=30)
    if forecasts:
        _store_forecast(forecasts)
        # TODO: send email via SendGrid / SMTP – placeholder print
        print("[Spend Forecast] Weekly forecast generated and stored.")
    # Schedule next week recursively
    background.add_task(weekly_forecast_task, background)

# FastAPI startup event to kick off the weekly job
async def start_forecast(background: BackgroundTasks):
    background.add_task(weekly_forecast_task, background)
