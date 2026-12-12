from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Barrier

import pytest
from conftest import register

BOOK = "/api/events/1/book"
MINE = "/api/bookings/me"
CANCEL = "/api/bookings/1/cancel"


def available(client, headers):
    return client.get("/api/events", headers=headers).json()[0]["seats_available"]


@pytest.mark.parametrize("value", [0, -1, True, 1.0, 2.5, "3", None, [], {}])
def test_reject_non_positive_or_non_integer_without_mutation(client, user, event, value):
    r = client.post(BOOK, headers=user, json={"tickets": value})
    assert r.status_code == 422 and "tickets" in r.json()["detail"]
    assert available(client, user) == 7
    assert client.get(MINE, headers=user).json() == []


def test_protected_and_missing_resources(client, user):
    for url in [BOOK, CANCEL]:
        assert client.post(url, json={"tickets": 1}).status_code == 401
        assert client.post(url, headers=user, json={"tickets": 1}).status_code == 404
    assert client.get(MINE).status_code == 401


def test_total_and_owner_history_survive_price_change(client, user, admin, event, clock):
    r = client.post(BOOK, headers=user, json={"tickets": 3})
    assert r.status_code == 201
    b = r.json()
    assert b["tickets"] == 3 and b["total_price"] == 599.85 and b["unit_price"] == 199.95
    assert b["status"] == "confirmed" and b["event_id"] == event["id"]
    assert b["user_id"] == client.get("/api/auth/me", headers=user).json()["id"]
    assert datetime.fromisoformat(b["booked_at"]) == clock.now
    assert available(client, user) == 4
    assert client.put("/api/events/1", headers=admin, json={"ticket_price": 350}).status_code == 200
    assert client.get(MINE, headers=admin).json() == []
    assert client.get(MINE, headers=user).json()[0]["total_price"] == 599.85
    assert client.delete("/api/events/1", headers=admin).status_code == 409


def test_sold_out_and_too_many_are_atomic(client, user, event):
    for n, status, left in [(8, 409, 7), (7, 201, 0), (1, 409, 0)]:
        r = client.post(BOOK, headers=user, json={"tickets": n})
        assert r.status_code == status
        if status == 409:
            assert "seat" in r.json()["detail"].lower()
        assert available(client, user) == left
    assert len(client.get(MINE, headers=user).json()) == 1


def test_only_owner_can_cancel_once_and_history_survives_archival(client, user, event, admin):
    client.post(BOOK, headers=user, json={"tickets": 2})
    other = register(client, "second@example.com")
    for headers in [other, admin]:
        assert client.post(CANCEL, headers=headers).status_code == 403
    assert available(client, user) == 5
    assert client.post(CANCEL, headers=user).json()["status"] == "cancelled"
    assert client.post(CANCEL, headers=user).status_code == 409
    assert available(client, user) == 7
    assert client.delete("/api/events/1", headers=admin).status_code == 204
    history = client.get(MINE, headers=user).json()
    assert history[0]["event"]["code"] == event["code"]
    assert history[0]["status"] == "cancelled"


@pytest.mark.parametrize("minute", [1, 2])
def test_exact_start_or_later_blocks_booking_and_cancellation(
    client, user, make_event, clock, minute
):
    make_event(starts_at="2030-01-01T12:01Z")
    assert client.post(BOOK, headers=user, json={"tickets": 2}).status_code == 201
    clock.now = clock.now.replace(minute=minute)
    for url in (BOOK, CANCEL):
        r = client.post(url, headers=user, json={"tickets": 1})
        assert r.status_code == 409 and "started" in r.text
    b = client.get(MINE, headers=user).json()[0]
    assert b["status"] == "confirmed" and b["event"]["seats_available"] == 5


def race(n, action):
    start = Barrier(n)

    def invoke(_):
        start.wait(timeout=5)
        return action()

    with ThreadPoolExecutor(max_workers=n) as workers:
        return list(workers.map(invoke, range(n)))


def test_race_for_last_ticket_and_double_cancellation(client, user, make_event):
    make_event(seats_available=1)
    results = race(8, lambda: client.post(BOOK, headers=user, json={"tickets": 1}).status_code)
    assert sorted(results) == [201] + [409] * 7
    assert len(client.get(MINE, headers=user).json()) == 1
    assert available(client, user) == 0
    cancellations = race(2, lambda: client.post(CANCEL, headers=user).status_code)
    assert sorted(cancellations) == [200, 409]
    assert available(client, user) == 1


def test_retry_key_scoped_to_account_and_payload(client, user, event, admin):
    def book(headers, n=2):
        return client.post(
            BOOK, headers={**headers, "Idempotency-Key": "example-key"}, json={"tickets": n}
        )

    results = race(4, lambda: book(user))
    assert all(r.is_success for r in results)
    assert len({r.json()["id"] for r in results}) == 1
    assert book(user, 3).status_code == 409
    assert book(admin).status_code == 201
    assert available(client, user) == 3


def test_decline_stale_quote(client, user, event):
    r = client.post(BOOK, headers=user, json={"tickets": 2, "expected_price": 149.99})
    assert r.status_code == 409 and "price" in r.text.lower()
    assert available(client, user) == 7


def test_capacity_reserves_space_for_returns(client, user, event, admin):
    client.post(BOOK, headers=user, json={"tickets": 1})
    assert (
        client.post("/api/events/1/add-seats", headers=admin, json={"seats": 999994}).status_code
        == 422
    )
    assert (
        client.put("/api/events/1", headers=admin, json={"seats_available": 1000000}).status_code
        == 422
    )
    assert available(client, user) == 6


def test_failure_between_decrement_and_insert_rolls_back(client, user, event):
    import sqlite3

    with client.app.state.db.connection(write=True) as db:
        db.execute("""CREATE TRIGGER fail BEFORE INSERT ON bookings
         BEGIN SELECT RAISE(ABORT, 'simulated storage failure'); END""")
    with pytest.raises(sqlite3.IntegrityError, match="simulated storage failure"):
        client.post(BOOK, headers=user, json={"tickets": 3})
    assert available(client, user) == 7
    assert client.get(MINE, headers=user).json() == []


def test_admin_cannot_reopen_started_event_to_bypass_deadline(client, admin, make_event, clock):
    make_event(starts_at="2030-01-01T12:01Z")
    clock.now = clock.now.replace(minute=1)
    res = client.put("/api/events/1", headers=admin, json={"starts_at": "2030-01-03T12:00Z"})
    assert res.status_code == 409
