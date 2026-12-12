"""Un seul client pour toute la suite : le serveur MCP ne démarre qu'une fois par processus."""

import os

os.environ.setdefault("TOWER_DATABASE_URL", "sqlite://")
os.environ.setdefault("TOWER_ADMIN_TOKEN", "secret-test")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c
