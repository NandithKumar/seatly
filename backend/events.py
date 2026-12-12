from datetime import UTC, datetime, time

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from .auth import admin, current_user
from .inventory import (
    AddSeats,
    Edit,
    Event,
    Price,
    ResourceId,
    check_capacity,
    get_event,
    iso,
    present,
    require_upcoming,
    reserved,
    save,
)

router = APIRouter(prefix="/api/events", tags=["Events"])


@router.post("", status_code=201, dependencies=[Depends(admin)])
def create(body: Event, request: Request):
    with request.app.state.db.connection(write=True) as db:
        return save(db, body, request.app.state.clock())


@router.put("/{event_id}", dependencies=[Depends(admin)])
def update(event_id: ResourceId, body: Edit, request: Request):
    with request.app.state.db.connection(write=True) as db:
        old = present(get_event(db, event_id))
        require_upcoming(old, request.app.state.clock())
        if body.version is not None and old["version"] != body.version:
            raise HTTPException(409, "Event changed. Close and reopen the editor for fresh data.")
        merged = {key: old[key] for key in Event.model_fields}
        merged.update(body.model_dump(exclude_unset=True, exclude={"version"}))
        check_capacity(db, event_id, merged["seats_available"])
        return save(db, Event(**merged), request.app.state.clock(), event_id)


@router.post("/{event_id}/add-seats", dependencies=[Depends(admin)])
def add_seats(event_id: ResourceId, body: AddSeats, request: Request):
    with request.app.state.db.connection(write=True) as db:
        old = get_event(db, event_id)
        require_upcoming(old, request.app.state.clock())
        check_capacity(db, event_id, old["seats_available"] + body.seats)
        db.execute(
            "UPDATE events SET seats_available=seats_available+?, version=version+1 WHERE id=?",
            (body.seats, event_id),
        )
        return present(get_event(db, event_id))


@router.delete("/{event_id}", status_code=204, dependencies=[Depends(admin)])
def remove(event_id: ResourceId, request: Request):
    with request.app.state.db.connection(write=True) as db:
        get_event(db, event_id)
        if reserved(db, event_id):
            raise HTTPException(409, "Cannot delete an event with confirmed bookings")
        db.execute("UPDATE events SET archived=1 WHERE id=?", (event_id,))
    return Response(status_code=204)


def bound(value, end):
    if value is None:
        return None
    try:
        point = datetime.fromisoformat(value)
        if len(value) == 10:
            point = datetime.combine(point.date(), time.max if end else time.min, UTC)
        if not point.tzinfo:
            raise ValueError
        return iso(point)
    except (ValueError, OverflowError):
        raise HTTPException(422, "Use YYYY-MM-DD or a timestamp with a timezone") from None


def listing(
    request,
    q="",
    name="",
    venue="",
    category="",
    date_from=None,
    date_to=None,
    min_price=None,
    max_price=None,
):
    lower, upper = bound(date_from, False), bound(date_to, True)
    if lower and upper and lower > upper:
        raise HTTPException(422, "Start date cannot exceed end date")
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(422, "Minimum price cannot exceed maximum price")
    clauses = ["archived=0", "starts_at>?"]
    args = [iso(request.app.state.clock())]
    for expr, value in [
        ("instr(fold(name),fold(?))", name.strip()),
        ("instr(fold(venue),fold(?))", venue.strip()),
        ("fold(category)=fold(?)", category.strip()),
        ("instr(fold(name||' '||venue||' '||category||' '||code),fold(?))", q.strip()),
        ("starts_at>=?", lower),
        ("starts_at<=?", upper),
        ("price_paise>=?", int(min_price * 100) if min_price is not None else None),
        ("price_paise<=?", int(max_price * 100) if max_price is not None else None),
    ]:
        if value is not None and value != "":
            clauses.append(expr)
            args.append(value)
    query = "SELECT * FROM events WHERE " + " AND ".join(clauses) + " ORDER BY starts_at,id"
    with request.app.state.db.connection() as db:
        return [present(row) for row in db.execute(query, args)]


@router.get("", dependencies=[Depends(current_user)])
def upcoming(request: Request):
    return listing(request)


@router.get("/search", dependencies=[Depends(current_user)])
def search(
    request: Request,
    q: str = "",
    name: str = "",
    venue: str = "",
    category: str = "",
    date_from: str | None = None,
    date_to: str | None = None,
    min_price: Price | None = None,
    max_price: Price | None = None,
):
    return listing(request, q, name, venue, category, date_from, date_to, min_price, max_price)
