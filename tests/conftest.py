import os

os.environ["DATABASE_URL"] = "sqlite:///./data/pytest_v2.db"
os.environ["AUTH_SECRET"] = (
    "test-secret-that-is-long-enough-for-v2-authentication"
)
os.environ["OWNER_EMAIL"] = "owner@test.local"
os.environ["OWNER_PASSWORD"] = "OwnerPassword123!"
os.environ["ENABLE_REPORT_SCHEDULER"] = "false"

import pytest
from fastapi.testclient import TestClient

from app.db.base import Base
from app.db.database import engine
from app.main import app


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    with TestClient(app) as test_client:
        yield test_client
    Base.metadata.drop_all(bind=engine)
