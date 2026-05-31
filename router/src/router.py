from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import numpy as np
from sentence_transformers import SentenceTransformer
import redis
import psycopg2
from typing import Dict, List, Optional
import os
from dotenv import load_dotenv

load_dotenv()

app = FastAPI(title="Axon Quality Router")

# Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize models and connections
model_router = SentenceTransformer('all-MiniLM-L6-v2')
redis_client = redis.Redis(host='localhost', port=6379, decode_responses=True)
conn = psycopg2.connect(os.getenv('DB_URL'))

class ModelSelectionRequest(BaseModel):
    prompt: str
    models: List[str] = ['gpt-4o', 'claude-3-sonnet', 'gemini-1.5-pro']
    complexity: Optional[str] = 'medium'

class QualityScoreRequest(BaseModel):
    prompt: str
    response: str
    model_used: str
    user_feedback: Optional[int] = None

# Model cost mapping (tokens per dollar)
MODEL_COSTS = {
    'gpt-4o': 0.001,
    'claude-3-sonnet': 0.0012,
    'gemini-1.5-pro': 0.0015,
    'gpt-4': 0.03,
    'claude-3-opus': 0.015
}

# Quality thresholds
QUALITY_THRESHOLDS = {
    'simple': 80,
    'medium': 85,
    'complex': 90
}

def calculate_complexity(prompt: str) -> str:
    """Prompt complexity classification"""
    word_count = len(prompt.split())
    technical_terms = len([word for word in prompt.split() if word.isupper()])

    if word_count < 20 or technical_terms < 2:
        return 'simple'
    elif word_count < 50:
        return 'medium'
    return 'complex'

def select_model(prompt: str, models: List[str], complexity: str) -> Dict:
    """Select optimal model based on prompt characteristics"""
    complexity = calculate_complexity(prompt)
    threshold = QUALITY_THRESHOLDS[complexity]

    # Default model selection logic
    model_selection = {
        'simple': 'gpt-4o',
        'medium': 'gpt-4o',
        'complex': 'claude-3-opus'
    }.get(complexity, models[0])

    return {
        'selected_model': model_selection,
        'threshold': threshold,
        'fallback_models': [m for m in models if m != model_selection]
    }

@app.post("/select-model")
async def model_selection_endpoint(request: ModelSelectionRequest):
    """Optimal model selection endpoint"""
    selection = select_model(request.prompt, request.models, request.complexity)
    return selection

@app.post("/cache-lookup")
async def cache_lookup_endpoint(request: ModelSelectionRequest):
    """Check semantic cache for a prompt and return cached response if similarity > threshold"""
    from .cache import lookup_similar
    cached = lookup_similar(request.prompt)
    if cached:
        return {"cached": True, "response": cached}
    return {"cached": False}

from .score_store import store_quality_score

@app.post("/score-response")
async def score_response(request: QualityScoreRequest):
    """Quality scoring endpoint"""
    # Embed both prompt and response
    prompt_embedding = model_router.encode(request.prompt)
    response_embedding = model_router.encode(request.response)

    # Calculate similarity score
    similarity = np.dot(prompt_embedding, response_embedding) / (
        np.linalg.norm(prompt_embedding) * np.linalg.norm(response_embedding)
    )

    # Calculate quality score (0-100)
    base_score = similarity * 100

    # Adjust based on user feedback
    if request.user_feedback:
        quality_score = (base_score * 0.7) + (request.user_feedback * 0.3)
    else:
        quality_score = base_score

    # Determine if threshold is met
    threshold = QUALITY_THRESHOLDS['medium']
    meets_threshold = quality_score >= threshold

    # Store score
    store_quality_score(request.prompt, request.response, request.model_used, quality_score)

    return {
        'score': round(quality_score, 2),
        'threshold': threshold,
        'meets_threshold': meets_threshold,
        'model_used': request.model_used
    }

# Helper to ensure shadow_runs table exists
def _ensure_shadow_table():
    # Existing function unchanged

    with conn.cursor() as cur:
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS shadow_runs (
                id SERIAL PRIMARY KEY,
                prompt TEXT NOT NULL,
                model_used TEXT NOT NULL,
                score REAL NOT NULL,
                created_at TIMESTAMPTZ DEFAULT NOW()
            );
            """
        )

def store_shadow_run(prompt: str, model_used: str, score: float):
    _ensure_shadow_table()
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO shadow_runs (prompt, model_used, score) VALUES (%s, %s, %s)",
            (prompt, model_used, score)
        )

@app.post("/shadow")
async def shadow_endpoint(request: ModelSelectionRequest):
    """Shadow mode endpoint – runs the full pipeline asynchronously and logs the result.
    The gateway fires‑and‑forgets this call; we return a quick 202.
    """
    # 1. Cache lookup (ignore result)
    from .cache import lookup_similar
    _ = lookup_similar(request.prompt)

    # 2. Model selection
    selection = select_model(request.prompt, request.models, request.complexity)
    selected_model = selection['selected_model']

    # 3. Simulate provider response – for shadow we just echo the prompt
    simulated_response = f"[Shadow] Echo of prompt: {request.prompt}"

    # 4. Quality scoring
    score_data = await score_response(QualityScoreRequest(
        prompt=request.prompt,
        response=simulated_response,
        model_used=selected_model,
        user_feedback=None
    ))

    # 5. Store shadow run data
    store_shadow_run(request.prompt, selected_model, score_data['score'])

    return {"status": "queued"}

# Register startup event for spend forecasting background task
@app.on_event("startup")
async def startup_event():
    from .forecast import start_forecast
    # FastAPI provides a BackgroundTasks object via dependency injection – we create a dummy one here
    from fastapi import BackgroundTasks
    background = BackgroundTasks()
    await start_forecast(background)

# Endpoint for usage logging (called by gateway)
@app.post("/log-usage")
async def log_usage_endpoint(request: dict):
    from .forecast import log_usage
    tokens = request.get('tokens')
    feature = request.get('feature')
    await log_usage(tokens, feature)
    return {"logged": True}

# POST /forecast – 30‑day spend projection
@app.post('/forecast')
async def forecast_endpoint():
    forecasts = _run_forecast(days=30)
    result = [{
        'date': fdate.isoformat(),
        'predicted_spend': round(spend, 4)
    } for fdate, spend in forecasts]
    return {'forecast': result}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)