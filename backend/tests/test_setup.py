import pytest
from fastapi.testclient import TestClient


def test_demo_is_explicit_and_restart_does_not_reset_inventory(tmp_path):
    from backend.server import build

    for index in range(2):
        with TestClient(build(tmp_path, demo=True)) as api:
            assert api.get("/api/config").json() == {"demo": True}
            for role, address in [("user", "guest@example.com"), ("admin", "host@example.com")]:
                r = api.post("/api/auth/login", json={"email": address, "password": "Seatly-demo1"})
                assert r.json()["user"]["role"] == role
            headers = {"Authorization": "Bearer " + r.json()["access_token"]}
            events = api.get("/api/events", headers=headers).json()
            assert len(events) >= 8
            if index == 0:
                old = events[0]["seats_available"]
                api.post(
                    f"/api/events/{events[0]['id']}/book", json={"tickets": 1}, headers=headers
                )
            else:
                assert events[0]["seats_available"] == old - 1
    with TestClient(build(tmp_path)) as api:
        assert not api.get("/api/config").json()["demo"]
        assert (
            api.post(
                "/api/auth/login", json={"email": address, "password": "Seatly-demo1"}
            ).status_code
            == 401
        )


def test_bootstrap_admin_does_not_elevate_existing_user(client, user):
    from conftest import CREDENTIALS

    from backend.server import provision

    with pytest.raises(ValueError):
        provision(client.app, **CREDENTIALS)
    provision(client.app, "owner@example.com", "long-random-password")
    r = client.post(
        "/api/auth/login", json={"email": "owner@example.com", "password": "long-random-password"}
    )
    assert r.json()["user"]["role"] == "admin"
