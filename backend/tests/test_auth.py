import sqlite3
from datetime import timedelta

import pytest
from conftest import CREDENTIALS, SECRET
from fastapi.testclient import TestClient

from backend.app import create_app


def test_account_survives_restart_without_storing_password(client, user, db_path, clock):
    with sqlite3.connect(db_path) as db:
        (encoded,) = db.execute("SELECT password_hash FROM users").fetchone()
        assert encoded.startswith("$argon2id$") and CREDENTIALS["password"] not in encoded
    with TestClient(create_app(db_path, SECRET, clock)) as fresh:
        login = fresh.post("/api/auth/login", json={**CREDENTIALS, "email": "DEV@example.com"})
        assert login.status_code == 200
        assert "password" not in login.text
        assert login.json()["user"]["role"] == "user"
        assert fresh.get("/api/auth/me", headers=user).json() == login.json()["user"]


def test_duplicate_email(client, user):
    r = client.post("/api/auth/register", json={**CREDENTIALS, "email": "DEV@example.com"})
    assert r.status_code == 409 and "email" in r.text.lower()


@pytest.mark.parametrize(
    "changes", [{"email": "bad"}, {"password": "short"}, {"role": "admin"}, {"name": "  "}]
)
def test_registration_rejects_invalid_data_and_role_injection(client, changes):
    r = client.post("/api/auth/register", json={**CREDENTIALS, **changes})
    assert r.status_code == 422
    assert CREDENTIALS["password"] not in r.text


def test_login_errors_do_not_reveal_membership(client, user):
    failures = [
        client.post("/api/auth/login", json={**CREDENTIALS, **change})
        for change in [{"email": "none@example.com"}, {"password": "incorrect"}]
    ]
    assert all(r.status_code == 401 for r in failures)
    assert failures[0].json() == failures[1].json()


def test_expiry_signature_and_missing_token(client, user, clock):
    assert client.get("/api/auth/me").status_code == 401
    assert (
        client.get(
            "/api/auth/me", headers={"Authorization": user["Authorization"] + "x"}
        ).status_code
        == 401
    )
    clock.now += timedelta(hours=2)
    assert client.get("/api/auth/me", headers=user).status_code == 401


def test_fail_closed_on_short_secret(db_path, clock):
    with pytest.raises(ValueError):
        create_app(db_path, "weak", clock)


def test_trimmed_display_name_and_removed_account(client):
    r = client.post("/api/auth/register", json={**CREDENTIALS, "name": "  Tara Rose  "})
    assert r.json()["user"]["name"] == "Tara Rose"
    with client.app.state.db.connection(write=True) as db:
        db.execute("DELETE FROM users")
    assert (
        client.get(
            "/api/auth/me", headers={"Authorization": "Bearer " + r.json()["access_token"]}
        ).status_code
        == 401
    )
