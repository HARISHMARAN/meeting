from __future__ import annotations

import os
from pathlib import Path

import pytest

TEST_DB = Path(__file__).resolve().parent / "meeting_test.db"
if TEST_DB.exists():
    TEST_DB.unlink()

os.environ.setdefault("DATABASE_URL", f"sqlite:///{TEST_DB}")
os.environ.setdefault("RUN_MIGRATIONS_ON_STARTUP", "true")
os.environ.setdefault("LLM_PROVIDER", "mock")
os.environ.setdefault("STT_PROVIDER", "mock")
os.environ.setdefault("BACKEND_CORS_ORIGINS", "http://localhost:3000")

from app.core.config import get_settings  # noqa: E402
from app.core.database import get_engine  # noqa: E402

get_settings.cache_clear()
get_engine.cache_clear()

from app.main import app  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture(scope="session")
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client

