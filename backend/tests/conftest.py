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
def db_path(tmp_path):
    return tmp_path / "tickets.sqlite3"


@pytest.fixture
def client(db_path, clock):
    with TestClient(create_app(db_path, SECRET, clock)) as api:
        yield api


def register(client, email=CREDENTIALS["email"]):
    result = client.post("/api/auth/register", json={**CREDENTIALS, "email": email})
    assert result.status_code == 201, result.text
    return {"Authorization": "Bearer " + result.json()["access_token"]}


@pytest.fixture
def user(client):
    return register(client)


@pytest.fixture
def admin(client):
    headers = register(client, "admin@example.com")
    with client.app.state.db.connection(write=True) as db:
        db.execute("UPDATE users SET role='admin' WHERE email='admin@example.com'")
    return headers


EVENT = dict(
    code="LIVE-42",
    name="Night Lights",
    venue="Arena, Pune",
    category="Concert",
    starts_at="2030-01-02T19:30:00+05:30",
    ticket_price=199.95,
    seats_available=7,
)


@pytest.fixture
def make_event(client, admin):
    def create(**changes):
        res = client.post("/api/events", headers=admin, json={**EVENT, **changes})
        assert res.status_code == 201, res.text
        return res.json()

    return create


@pytest.fixture
def event(make_event):
    return make_event()
