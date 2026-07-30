from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.config import Settings
from app.main import create_app


@pytest.fixture
def client(tmp_path: Path):
    database_path = (tmp_path / "test.db").as_posix()
    settings = Settings(
        database_url=f"sqlite:///{database_path}",
        force_demo_mode=True,
        groq_api_key=None,
        groq_model="llama-3.3-70b-versatile",
    )
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client
