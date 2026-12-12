"""Exercise the actual loopback HTTP server using 20 different signed-in accounts."""

import socket
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier

import httpx

BUYERS = 20
PLACES = 12
ROOT = Path(__file__).resolve().parents[1]


def compete(headers, action):
    gate = Barrier(len(headers))

    def simultaneous(auth):
        gate.wait(timeout=15)
        return auth, action(auth)

    with ThreadPoolExecutor(max_workers=len(headers)) as pool:
        return list(pool.map(simultaneous, headers))


def exercise(client):
    def account(endpoint, email):
        result = client.post(
            "/api/auth/" + endpoint, json={"email": email, "password": "Seatly-demo1"}
        )
        result.raise_for_status()
        return {"Authorization": "Bearer " + result.json()["access_token"]}

    admin = account("login", "host@example.com")
    accounts = [account("register", f"buyer{i}@example.com") for i in range(BUYERS)]
    created = client.post(
        "/api/events",
        headers=admin,
        json={
            "name": "Inventory check",
            "code": "CHECK",
            "category": "Concert",
            "venue": "Hyderabad",
            "starts_at": "2099-01-01T19:00:00+05:30",
            "ticket_price": 49.95,
            "seats_available": PLACES,
        },
    )
    created.raise_for_status()
    event_id = created.json()["id"]

    def remaining():
        result = client.get("/api/events/search", params={"name": "Inventory check"}, headers=admin)
        result.raise_for_status()
        return result.json()[0]["seats_available"]

    def book(headers):
        return client.post(f"/api/events/{event_id}/book", headers=headers, json={"tickets": 1})

    results = compete(accounts, book)
    counts = Counter(response.status_code for _, response in results)
    assert counts == {201: PLACES, 409: BUYERS - PLACES}, counts
    assert remaining() == 0
    winners = [(auth, r.json()["id"]) for auth, r in results if r.status_code == 201]
    assert len({key for _, key in winners}) == PLACES
    print(
        f"{BUYERS} customers, {PLACES} seats, {counts[201]} confirmations, {counts[409]} conflicts, 0 available"
    )

    def cancel(pair):
        auth, key = pair
        return client.post(f"/api/bookings/{key}/cancel", headers=auth)

    cancellations = compete(winners * 2, cancel)
    counts = Counter(response.status_code for _, response in cancellations)
    assert counts == {200: PLACES, 409: PLACES}, counts
    assert remaining() == PLACES
    print(
        f"{len(cancellations)} cancellation attempts, {counts[200]} accepted, {counts[409]} conflicts, {PLACES} available"
    )


def main():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = str(sock.getsockname()[1])
    with (
        TemporaryDirectory() as temp,
        httpx.Client(base_url="http://127.0.0.1:" + port, timeout=20, trust_env=False) as client,
    ):
        server = subprocess.Popen(
            [sys.executable, "-m", "backend.server", "--demo", "--data", temp, "--port", port],
            cwd=ROOT,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            for _ in range(100):
                if server.poll() is not None:
                    raise RuntimeError("Test server stopped during startup")
                try:
                    if client.get("/api/config").status_code == 200:
                        break
                except httpx.ConnectError:
                    pass
                time.sleep(0.1)
            else:
                raise RuntimeError("Test server did not become ready")
            exercise(client)
        finally:
            server.terminate()
            server.wait(timeout=10)


if __name__ == "__main__":
    main()
