import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Tests never call a real LLM and never touch the developer's database.
os.environ["LLM_MODE"] = "mock"


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_MODE", "mock")
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    from app import db
    db.init_db()
    yield


@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    from app.main import app
    with TestClient(app) as c:
        yield c


def make_profile(**overrides):
    base = {
        "goal": "hypertrophy", "level": "intermediate", "days_per_week": 3, "session_minutes": 60,
        "equipment": ["body only", "dumbbell", "barbell", "cable", "machine"],
        "injuries": [], "notes": "",
    }
    base.update(overrides)
    return base
