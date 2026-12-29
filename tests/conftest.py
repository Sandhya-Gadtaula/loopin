"""Tests run against a real PostgreSQL database named in TEST_DATABASE_URL.
Its tables are wiped, so never point it at data you care about."""
import os

TEST_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://loopin:loopin@localhost:5432/loopin_test")
if not TEST_URL.split("?")[0].endswith("_test"):
    raise RuntimeError("TEST_DATABASE_URL must point to a database whose name ends in _test")
os.environ["DATABASE_URL"] = TEST_URL
os.environ["SECRET_KEY"] = "test-secret-key-that-is-long-enough-123456"
os.environ["ENVIRONMENT"] = "development"

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core import rate_limit
from app.db.session import SessionLocal, engine
from app.main import app

BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session", autouse=True)
def schema():
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    command.upgrade(config, "head")  # tests use the same migrations as production


@pytest.fixture(autouse=True)
def clean():
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE users CASCADE"))
    for limiter in (rate_limit.login_limiter, rate_limit.register_limiter, rate_limit.password_limiter):
        limiter.reset()


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


ASHA = {"name": "Asha", "email": "asha@example.com", "password": "correct horse 42",
        "timezone": "Asia/Kathmandu", "currency": "NPR"}


@pytest.fixture
def asha(client):
    response = client.post("/api/v1/auth/register", json=ASHA)
    assert response.status_code == 201, response.text
    return response.json()


def bearer(session: dict) -> dict:
    return {"Authorization": f"Bearer {session['access_token']}"}
