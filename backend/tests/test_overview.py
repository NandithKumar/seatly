from conftest import register

URL = "/api/admin/events"


def test_sales_are_admin_only(client, user):
    assert client.get(URL).status_code == 401
    assert client.get(URL, headers=user).status_code == 403


def test_totals_use_confirmed_tickets_and_price_snapshots(client, admin, user, event, make_event):
    another = register(client, "someone@example.com")
    make_event(code="OTH", name="Comedy Show")
    first = client.post("/api/events/1/book", headers=user, json={"tickets": 2}).json()
    client.put("/api/events/1", headers=admin, json={"ticket_price": 100})
    client.post("/api/events/1/book", headers=another, json={"tickets": 3})

    def report():
        result = client.get(URL, headers=admin, params={"q": "night"})
        assert result.status_code == 200
        assert "user_id" not in result.text and "email" not in result.text
        (item,) = result.json()
        return item["confirmed_tickets"], item["booked_paise"], item["seats_available"]

    assert report() == (5, 69990, 2)
    client.post("/api/bookings/" + str(first["id"]) + "/cancel", headers=user)
    assert report() == (3, 30000, 4)
    second = client.get(URL, headers=admin).json()[1]
    assert second["confirmed_tickets"] == second["booked_paise"] == 0
