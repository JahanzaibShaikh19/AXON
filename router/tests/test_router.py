import os
import sys
import pytest
import requests

# Assuming the FastAPI app runs on localhost:8000 during tests
BASE_URL = 'http://localhost:8000'

@pytest.fixture(scope='module')
def start_router():
    # Start the router process
    from subprocess import Popen
    proc = Popen([sys.executable, '-m', 'uvicorn', 'src.router:app', '--host', '0.0.0.0', '--port', '8000'], cwd=os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
    # Wait a moment for it to start
    import time; time.sleep(2)
    yield
    proc.terminate()
    proc.wait()

def test_model_selection(start_router):
    payload = {"prompt": "Simple test", "models": ["gpt-4o"], "complexity": "simple"}
    r = requests.post(f"{BASE_URL}/select-model", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data['selected_model'] in ['gpt-4o']
    assert 'threshold' in data

def test_cache_lookup_miss(start_router):
    payload = {"prompt": "Unique prompt that is not cached"}
    r = requests.post(f"{BASE_URL}/cache-lookup", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert data['cached'] is False

def test_quality_score(start_router):
    payload = {
        "prompt": "What is AI?",
        "response": "Artificial Intelligence is…",
        "model_used": "gpt-4o"
    }
    r = requests.post(f"{BASE_URL}/score-response", json=payload)
    assert r.status_code == 200
    data = r.json()
    assert 'score' in data
    assert 0 <= data['score'] <= 100
