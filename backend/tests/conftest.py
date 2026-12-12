from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from backend.app import create_app

SECRET = "test-only-signing-material-at-least-32-characters"
CREDENTIALS = {"email": "dev@example.com", "password": "only-for-testing"}


@pytest.fixture
def clock():
    class Clock:
        now = datetime(2030, 1, 1, 12, tzinfo=UTC)

        def __call__(self):
            return self.now

    return Clock()


@pytest.fixture
def path(tmp_path):
    return tmp_path / "tickets.sqlite3"


@pytest.fixture
def client(path, clock):
    with TestClient(create_app(path, SECRET, clock)) as api:
        yield api


def register(client, email=CREDENTIALS["email"]):
    result = client.post("/api/auth/register", json={**CREDENTIALS, "email": email})
    assert result.status_code == 201, result.text
    return {"Authorization": "Bearer " + result.json()["access_token"]}


@pytest.fixture
def user(client):
    return register(client)
