import os
import tempfile

tmp = tempfile.mkdtemp()
# must be set before the app is imported
os.environ.update(DATABASE_URL=os.getenv("TEST_DATABASE_URL") or f"sqlite:///{tmp}/test.db", CHROMA_DIR=f"{tmp}/chroma",
                  EMBEDDING_BACKEND="hashing", MIN_SIMILARITY="0.2", GOOGLE_API_KEY="", WEBHOOK_URL="",
                  SECRET_KEY="test-only-secret-key-that-is-long-enough", RATE_LIMIT_PER_MINUTE="1000")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend.database.db import Base, SessionLocal, engine  # noqa: E402
from backend.main import app  # noqa: E402
from backend.models.tables import User  # noqa: E402
from backend.rag import pipeline  # noqa: E402
from backend.utils import security  # noqa: E402

PASSWORD = "Test-pass-123"


@pytest.fixture(autouse=True)
def clean_state():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    ids = pipeline.collection().get()["ids"]
    if ids:
        pipeline.collection().delete(ids=ids)
    security._hits.clear()
    with SessionLocal() as db:
        hashed = security.hash_password(PASSWORD)
        for i, (name, role) in enumerate([("admin", "admin"), ("asha", "user"), ("ravi", "user")]):
            db.add(User(username=name, password_hash=hashed, role=role, employee_id=f"E{i}"))
        db.commit()


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def login(client):
    def _login(name):
        res = client.post("/api/auth/login", json={"username": name, "password": PASSWORD})
        return {"Authorization": f"Bearer {res.json()['token']}"}
    return _login
