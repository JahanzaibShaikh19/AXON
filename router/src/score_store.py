import os
import psycopg2
from psycopg2.extras import Json

# Reuse DB connection from router.py (assuming same env var)
conn = psycopg2.connect(os.getenv('DB_URL'))
conn.autocommit = True

def _ensure_score_table():
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS quality_scores (
                id SERIAL PRIMARY KEY,
                prompt TEXT NOT NULL,
                response TEXT NOT NULL,
                model_used TEXT NOT NULL,
                score REAL NOT NULL,
                created_at TIMESTAMPTZ DEFAULT NOW()
            );
            """
        )

def store_quality_score(prompt: str, response: str, model_used: str, score: float):
    _ensure_score_table()
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO quality_scores (prompt, response, model_used, score) VALUES (%s, %s, %s, %s)",
            (prompt, response, model_used, score)
        )
