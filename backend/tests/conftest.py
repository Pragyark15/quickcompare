import os
import tempfile

# Must be set before the app is imported. TEST_DATABASE_URL runs the suite on PostgreSQL.
# WARNING: the tests drop every table in that database.
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL") or f"sqlite:///{tempfile.mkdtemp()}/test.db"
os.environ.update(APP_ENV="development", SEED_DEMO_DATA="true", REFRESH_MINUTES="0", ANTHROPIC_API_KEY="", FEED_URL="")

import bcrypt  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402

_gensalt = bcrypt.gensalt
bcrypt.gensalt = lambda: _gensalt(rounds=4)  # fast hashing in tests only


@pytest.fixture
def client():
    Base.metadata.drop_all(engine)
    with TestClient(app) as test_client:  # startup creates tables and seeds
        yield test_client


@pytest.fixture
def db(client):
    with SessionLocal() as session:
        yield session


@pytest.fixture
def auth(client):
    def headers(who: str) -> dict:
        response = client.post("/api/auth/login", json={"email": f"{who}@example.com", "password": "Demo@12345"})
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['token']}"}

    return headers


@pytest.fixture
def products(client):
    return {p["name"]: p for p in client.get("/api/products").json()}
