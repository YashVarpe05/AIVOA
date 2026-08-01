from __future__ import annotations

from pathlib import Path

import pytest
from app.config import Settings
from app.main import create_app
from fastapi.testclient import TestClient


@pytest.mark.parametrize(
    ("raw_url", "normalized_url"),
    [
        (
            "postgres://aivoa:secret@db.example.com:5432/aivoa",
            "postgresql+psycopg://aivoa:secret@db.example.com:5432/aivoa",
        ),
        (
            "postgresql://aivoa:secret@db.example.com:5432/aivoa",
            "postgresql+psycopg://aivoa:secret@db.example.com:5432/aivoa",
        ),
        (
            "postgresql+psycopg://aivoa:secret@db.example.com:5432/aivoa",
            "postgresql+psycopg://aivoa:secret@db.example.com:5432/aivoa",
        ),
    ],
)
def test_managed_postgres_urls_use_psycopg(
    raw_url: str,
    normalized_url: str,
) -> None:
    settings = Settings(database_url=raw_url)
    assert settings.database_url == normalized_url


def test_frontend_build_is_served_without_shadowing_api(tmp_path: Path) -> None:
    frontend_dist = tmp_path / "static"
    frontend_dist.mkdir()
    (frontend_dist / "index.html").write_text(
        "<!doctype html><title>AIVOA deployed</title>",
        encoding="utf-8",
    )
    database_path = (tmp_path / "static-test.db").as_posix()
    app = create_app(
        Settings(
            database_url=f"sqlite:///{database_path}",
            frontend_dist_dir=frontend_dist,
            force_demo_mode=True,
        )
    )

    with TestClient(app) as client:
        root = client.get("/")
        health = client.get("/api/health")

    assert root.status_code == 200
    assert "AIVOA deployed" in root.text
    assert health.status_code == 200
    assert health.json()["status"] == "ok"


def test_production_rejects_ephemeral_sqlite() -> None:
    with pytest.raises(ValueError, match="must use PostgreSQL"):
        Settings(environment="production", database_url="sqlite:///demo.db")
