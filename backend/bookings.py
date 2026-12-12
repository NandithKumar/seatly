from fastapi import APIRouter, Depends, Header, HTTPException, Request

from .auth import current_user
from .inventory import Count, Input, Price, ResourceId, get_event, iso, present, require_upcoming

router = APIRouter(prefix="/api", tags=["Bookings"])


class Order(Input):
    tickets: Count
    expected_price: Price | None = None


def history(db, user_id, booking_id=None):
    # Fetch events in the same read snapshot and include archived rows for old receipts.
    sql = """SELECT e.*, b.id AS booking_id, b.user_id, b.event_id, b.tickets,
             b.unit_paise,b.total_paise,b.booked_at,b.cancelled_at,b.status
             FROM bookings b JOIN events e ON b.event_id=e.id
             WHERE b.user_id=? AND (? IS NULL OR b.id=?) ORDER BY b.id DESC"""
    result = []
    for row in db.execute(sql, (user_id, booking_id, booking_id)):
        data = dict(row)
        item = {
            field: data.pop(field)
            for field in ("user_id", "event_id", "tickets", "booked_at", "cancelled_at", "status")
        }
        item["id"] = data.pop("booking_id")
        item["unit_price"] = data.pop("unit_paise") / 100
        item["total_price"] = data.pop("total_paise") / 100
        item["event"] = present(data)
        result.append(item)
    return result


@router.get("/bookings/me")
def mine(request: Request, user=Depends(current_user)):
    with request.app.state.db.connection() as db:
        return history(db, user["id"])


@router.post("/events/{event_id}/book", status_code=201)
def book(
    event_id: ResourceId,
    body: Order,
    request: Request,
    user=Depends(current_user),
    idempotency_key: str | None = Header(
        default=None, min_length=1, max_length=100, pattern=r"^[a-zA-Z0-9_-]+$"
    ),
):
    uid = user["id"]
    # Acquire the writer lock BEFORE checking the clock, retry key or availability.
    with request.app.state.db.connection(write=True) as db:
        if idempotency_key:
            prior = db.execute(
                "SELECT * FROM bookings WHERE user_id=? AND retry_key=?", (uid, idempotency_key)
            ).fetchone()
            if prior:
                if prior["event_id"] != event_id or prior["tickets"] != body.tickets:
                    raise HTTPException(409, "Retry key belongs to another order")
                return history(db, uid, prior["id"])[0]
        event = get_event(db, event_id)
        now = request.app.state.clock()
        require_upcoming(event, now)
        price = event["price_paise"]
        if body.expected_price is not None and int(body.expected_price * 100) != price:
            raise HTTPException(
                409, "Ticket price changed. Reopen the event to review the new price."
            )
        changed = db.execute(
            """UPDATE events SET seats_available=seats_available-?,version=version+1
                    WHERE id=? AND seats_available>=?""",
            (body.tickets, event_id, body.tickets),
        )
        if not changed.rowcount:
            raise HTTPException(409, f"Only {event['seats_available']} seats available")
        new = db.execute(
            """INSERT INTO bookings
                (user_id,event_id,tickets,unit_paise,total_paise,booked_at,retry_key)
                VALUES (?,?,?,?,?,?,?)""",
            (uid, event_id, body.tickets, price, price * body.tickets, iso(now), idempotency_key),
        )
        return history(db, uid, new.lastrowid)[0]


@router.post("/bookings/{booking_id}/cancel")
def cancel(booking_id: ResourceId, request: Request, user=Depends(current_user)):
    with request.app.state.db.connection(write=True) as db:
        order = db.execute("SELECT * FROM bookings WHERE id=?", (booking_id,)).fetchone()
        if not order:
            raise HTTPException(404, "Booking not found")
        if order["user_id"] != user["id"]:
            raise HTTPException(403, "Only the booking owner can cancel")
        if order["status"] == "cancelled":
            raise HTTPException(409, "Already cancelled")
        now = request.app.state.clock()
        require_upcoming(get_event(db, order["event_id"]), now)
        db.execute(
            "UPDATE bookings SET status='cancelled',cancelled_at=? WHERE id=?",
            (iso(now), booking_id),
        )
        db.execute(
            "UPDATE events SET seats_available=seats_available+?,version=version+1 WHERE id=?",
            (order["tickets"], order["event_id"]),
        )
        return history(db, user["id"], booking_id)[0]
