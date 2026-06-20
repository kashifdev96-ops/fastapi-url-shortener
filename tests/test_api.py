"""End-to-end API tests using FastAPI's TestClient against a temp SQLite DB.

All tests run fully offline. The application's database engine and session
factory are rebound to a throwaway SQLite file under ``tmp_path`` so no real
database or network access is required.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.database as database
import app.main as main
from app.config import get_settings
from app.database import Base, get_db
from app.ratelimit import reset_rate_limiter


@pytest.fixture
def client(tmp_path, monkeypatch) -> Iterator[TestClient]:
    """Yield a TestClient backed by an isolated temporary SQLite database."""

    db_path = tmp_path / "test.db"
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(
        bind=engine, autocommit=False, autoflush=False, future=True
    )

    # Point the app's module-level engine/session at the temp database so the
    # lifespan's ``init_db()`` (which uses ``database.engine``) creates tables
    # in the right place.
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setattr(database, "SessionLocal", TestingSessionLocal)
    Base.metadata.create_all(bind=engine)

    # Generous, deterministic rate limit so functional tests never trip it.
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "1000")
    monkeypatch.setenv("BASE_URL", "http://testserver")
    get_settings.cache_clear()
    reset_rate_limiter()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    main.app.dependency_overrides[get_db] = override_get_db

    with TestClient(main.app) as test_client:
        yield test_client

    main.app.dependency_overrides.clear()
    get_settings.cache_clear()
    reset_rate_limiter()


def test_shorten_returns_code(client: TestClient) -> None:
    resp = client.post("/api/shorten", json={"url": "https://example.com/path"})
    assert resp.status_code == 201
    body = resp.json()
    assert body["code"]
    assert body["target_url"] == "https://example.com/path"
    assert body["short_url"].endswith("/" + body["code"])


def test_redirect_307_and_increments_hits(client: TestClient) -> None:
    code = client.post("/api/shorten", json={"url": "https://example.com/dest"}).json()["code"]

    resp = client.get(f"/{code}", follow_redirects=False)
    assert resp.status_code == 307
    assert resp.headers["location"] == "https://example.com/dest"

    # Hit it again; stats should report two redirects.
    client.get(f"/{code}", follow_redirects=False)
    stats = client.get(f"/api/stats/{code}").json()
    assert stats["hits"] == 2


def test_stats_reflects_hit_count(client: TestClient) -> None:
    code = client.post("/api/shorten", json={"url": "https://example.org"}).json()["code"]

    stats = client.get(f"/api/stats/{code}").json()
    assert stats["code"] == code
    assert stats["target_url"] == "https://example.org/"
    assert stats["hits"] == 0
    assert "created_at" in stats


def test_unknown_code_404(client: TestClient) -> None:
    assert client.get("/api/stats/doesnotexist").status_code == 404
    assert client.get("/zzzzzz", follow_redirects=False).status_code == 404


def test_invalid_url_rejected_422(client: TestClient) -> None:
    assert client.post("/api/shorten", json={"url": "not-a-valid-url"}).status_code == 422
    assert client.post("/api/shorten", json={}).status_code == 422


def test_healthz(client: TestClient) -> None:
    resp = client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
