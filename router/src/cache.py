import os
import numpy as np
import psycopg2
from psycopg2.extras import Json
from sentence_transformers import SentenceTransformer

# Initialize embedding model (same as used in router)
embed_model = SentenceTransformer('all-MiniLM-L6-v2')

# Database connection (reuse same DB_URL env)
conn = psycopg2.connect(os.getenv('DB_URL'))
conn.autocommit = True

def _ensure_table():
    """Create the prompts table with pgvector column if it does not exist."""
    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE EXTENSION IF NOT EXISTS vector;
            CREATE TABLE IF NOT EXISTS prompt_cache (
                id SERIAL PRIMARY KEY,
                embedding VECTOR(384),
                prompt TEXT NOT NULL,
                response JSONB,
                created_at TIMESTAMPTZ DEFAULT NOW()
            );
            CREATE INDEX IF NOT EXISTS idx_prompt_cache_embedding ON prompt_cache USING ivfflat (embedding vector_l2_ops) WITH (lists = 100);
            """
        )

def store_prompt_response(prompt: str, response: dict):
    """Store a prompt and its response in the cache.
    The prompt is embedded and saved alongside the JSON response.
    """
    _ensure_table()
    embedding = embed_model.encode(prompt).astype(float)
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO prompt_cache (embedding, prompt, response) VALUES (%s, %s, %s)",
            (embedding.tolist(), prompt, Json(response))
        )

def lookup_similar(prompt: str, similarity_threshold: float = 0.92):
    """Find the most similar cached prompt above the similarity threshold.
    Returns the stored response dict if found, otherwise None.
    """
    _ensure_table()
    query_emb = embed_model.encode(prompt).astype(float)
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT response, 1 - (embedding <=> %s) AS similarity
            FROM prompt_cache
            ORDER BY embedding <=> %s
            LIMIT 1;
            """,
            (query_emb.tolist(), query_emb.tolist())
        )
        row = cur.fetchone()
        if row and row[1] >= similarity_threshold:
            return row[0]
    return None