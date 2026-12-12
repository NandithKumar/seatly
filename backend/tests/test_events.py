import pytest
from conftest import EVENT


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("POST", "/api/events", EVENT),
        ("PUT", "/api/events/1", {"name": "Updated"}),
        ("POST", "/api/events/1/add-seats", {"seats": 1}),
        ("DELETE", "/api/events/1", None),
    ],
)
def test_admin_only(client, user, method, path, body):
    assert client.request(method, path, json=body).status_code == 401
    assert client.request(method, path, json=body, headers=user).status_code == 403


@pytest.mark.parametrize("path", ["/api/events", "/api/events/search"])
def test_reads_require_authentication(client, path):
    assert client.get(path).status_code == 401


def test_lifecycle(client, admin, user, event):
    url = f"/api/events/{event['id']}"
    r = client.put(
        url, headers=admin, json={"name": "New", "seats_available": 1, "code": "live-42"}
    )
    assert r.json()["name"] == "New"
    assert r.json()["code"] == "LIVE-42"
    assert (
        client.post(url + "/add-seats", headers=admin, json={"seats": 50}).json()["seats_available"]
        == 51
    )
    assert client.delete(url, headers=admin).status_code == 204
    assert client.get("/api/events", headers=user).json() == []
    assert client.delete(url, headers=admin).status_code == 404


def test_duplicate_codes_on_create_and_edit(client, admin, event, make_event):
    other = make_event(code="NEW")
    for method, path, data in [
        ("post", "/api/events", {**EVENT, "code": " live-42 "}),
        ("put", f"/api/events/{other['id']}", {"code": "live-42"}),
    ]:
        res = client.request(method, path, headers=admin, json=data)
        assert res.status_code == 409 and "code" in res.text.lower()
    assert {e["code"] for e in client.get("/api/events", headers=admin).json()} == {
        "NEW",
        "LIVE-42",
    }


def test_stale_edit_cannot_undo_new_inventory(client, admin, event):
    url = f"/api/events/{event['id']}"
    client.post(url + "/add-seats", headers=admin, json={"seats": 3})
    res = client.put(url, headers=admin, json={"version": event["version"], "seats_available": 7})
    assert res.status_code == 409
    assert client.get("/api/events", headers=admin).json()[0]["seats_available"] == 10


@pytest.mark.parametrize("bad", [0, -1, True, 1.5, "2", None])
def test_add_seats_validation(client, admin, event, bad):
    assert (
        client.post("/api/events/1/add-seats", headers=admin, json={"seats": bad}).status_code
        == 422
    )
    assert client.get("/api/events", headers=admin).json()[0]["seats_available"] == 7


@pytest.mark.parametrize(
    "bad",
    [
        {"code": "   "},
        {"name": " "},
        {"venue": ""},
        {"category": ""},
        {"ticket_price": -1},
        {"ticket_price": 4.239},
        {"ticket_price": True},
        {"seats_available": -1},
        {"starts_at": "2031-05-02T14:00:00"},
        {"starts_at": "2029-01-01T12:00Z"},
    ],
)
def test_event_validation(client, admin, bad):
    assert client.post("/api/events", headers=admin, json={**EVENT, **bad}).status_code == 422


def test_upcoming_sorted_and_search_is_composable(client, user, make_event, clock):
    later = make_event(
        code="FUN",
        name="Day Out",
        venue="Park",
        category="Comedy",
        starts_at="2030-01-04T01:00Z",
        ticket_price=0,
        seats_available=0,
    )
    first = make_event()

    def search(**params):
        return client.get("/api/events/search", headers=user, params=params)

    assert client.get("/api/events", headers=user).json() == [first, later]
    assert search(
        name="LIGHT",
        venue="pune",
        category="concert",
        date_from="2030-01-02",
        date_to="2030-01-02",
        min_price="199.95",
        max_price="199.95",
    ).json() == [first]
    for params in (
        {"name": "%left"},
        {"venue": "arena", "category": "comedy"},
        {"min_price": 200},
        {"date_to": "2030-01-02T13:59Z"},
        {"date_from": "2030-01-05"},
        {"q": "%"},
    ):
        assert search(**params).json() == []
    assert search(q="parK").json() == [later]
    assert search(max_price=0).json() == [later]
    for params in (
        {"date_from": "2031-01-01", "date_to": "2030-01-01"},
        {"min_price": 10, "max_price": 2},
        {"max_price": -2},
        {"date_to": "yesterday"},
    ):
        assert search(**params).status_code == 422
    clock.now = clock.now.replace(day=2, hour=14)
    new = client.post(
        "/api/auth/login", json={"email": "dev@example.com", "password": "only-for-testing"}
    )
    token = {"Authorization": "Bearer " + new.json()["access_token"]}
    assert client.get("/api/events", headers=token).json() == [later]


@pytest.mark.parametrize(
    "body", [{}, {"version": 1}, {"name": None}, {"code": " "}, {"seats_available": False}]
)
def test_edit_rejects_empty_or_malformed_fields(client, admin, event, body):
    assert client.put("/api/events/1", headers=admin, json=body).status_code == 422
    assert client.get("/api/events", headers=admin).json() == [event]


def test_invalid_calendar_bounds_and_large_ids(client, user):
    response = client.get(
        "/api/events/search", headers=user, params={"date_to": "2030-01-02T02:00"}
    )
    assert response.status_code == 422
    too_big = 2**65
    for url in [f"/api/events/{too_big}/book", f"/api/bookings/{too_big}/cancel"]:
        assert client.post(url, headers=user, json={"tickets": 1}).status_code == 422


def test_unicode_search(client, user, make_event):
    item = make_event(name="Été au théâtre", venue="Café Mocha")
    for params in [{"name": "été"}, {"q": "THÉÂTRE"}, {"venue": "CAFÉ"}]:
        assert client.get("/api/events/search", params=params, headers=user).json() == [item]
