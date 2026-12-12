import sqlite3
from datetime import UTC, datetime, time
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator

from .auth import admin, current_user

router = APIRouter(prefix="/api/events", tags=["Events"])
Code = Annotated[str, StringConstraints(min_length=1, max_length=40, pattern=r"^[a-zA-Z0-9_-]+$")]
Label = Annotated[str, StringConstraints(min_length=1, max_length=140)]
Price = Annotated[Decimal, Field(ge=0, le=9999999, decimal_places=2)]
Seats = Annotated[int, Field(ge=0, le=1000000, strict=True)]
Count = Annotated[int, Field(gt=0, le=1000000, strict=True)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Event(Input):
    code: Code
    name: Label
    venue: Label
    category: Label
    starts_at: AwareDatetime
    ticket_price: Price
    seats_available: Seats


class Edit(Input):
    code: Code | None = None
    name: Label | None = None
    venue: Label | None = None
    category: Label | None = None
    starts_at: AwareDatetime | None = None
    ticket_price: Price | None = None
    seats_available: Seats | None = None
    version: int | None = Field(default=None, ge=1, strict=True)

    @model_validator(mode="after")
    def check_fields(self):
        if (
            not self.model_fields_set - {"version"}
            or None in self.model_dump(exclude_unset=True).values()
        ):
            raise ValueError("Provide at least one event field and omit nulls")
        return self


class AddSeats(Input):
    seats: Count


def iso(instant):
    return instant.astimezone(UTC).isoformat(timespec="microseconds")


def get_event(db, event_id):
    row = db.execute("SELECT * FROM events WHERE id=? AND archived=0", (event_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Event not found")
    return row


def present(row):
    data = dict(row)
    del data["archived"]
    data["ticket_price"] = data.pop("price_paise") / 100
    return data


def require_upcoming(row, now):
    if row["starts_at"] <= iso(now):
        raise HTTPException(409, "This event has already started")


def save(db, body, now, event_id=None):
    if body.starts_at <= now:
        raise HTTPException(422, "Event start must be in the future")
    values = (
        body.code.upper(),
        body.name,
        body.venue,
        body.category,
        iso(body.starts_at),
        int(body.ticket_price * 100),
        body.seats_available,
    )
    try:
        if event_id is None:
            event_id = db.execute(
                """INSERT INTO events
                    (code,name,venue,category,starts_at,price_paise,seats_available)
                    VALUES (?,?,?,?,?,?,?)""",
                values,
            ).lastrowid
        else:
            db.execute(
                """UPDATE events SET code=?,name=?,venue=?,category=?,starts_at=?,
                    price_paise=?,seats_available=?,version=version+1 WHERE id=?""",
                (*values, event_id),
            )
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Event code already exists. Choose another code.") from None
    return present(get_event(db, event_id))


@router.post("", status_code=201, dependencies=[Depends(admin)])
def create(body: Event, request: Request):
    with request.app.state.db.connection(write=True) as db:
        return save(db, body, request.app.state.clock())


@router.put("/{event_id}", dependencies=[Depends(admin)])
def update(event_id: int, body: Edit, request: Request):
    with request.app.state.db.connection(write=True) as db:
        old = present(get_event(db, event_id))
        if body.version is not None and old["version"] != body.version:
            raise HTTPException(409, "Event changed. Close and reopen the editor for fresh data.")
        merged = {key: old[key] for key in Event.model_fields}
        merged.update(body.model_dump(exclude_unset=True, exclude={"version"}))
        return save(db, Event(**merged), request.app.state.clock(), event_id)


@router.post("/{event_id}/add-seats", dependencies=[Depends(admin)])
def add_seats(event_id: int, body: AddSeats, request: Request):
    with request.app.state.db.connection(write=True) as db:
        old = get_event(db, event_id)
        require_upcoming(old, request.app.state.clock())
        if old["seats_available"] + body.seats > 1000000:
            raise HTTPException(422, "Maximum availability is 1,000,000 seats")
        db.execute(
            "UPDATE events SET seats_available=seats_available+?, version=version+1 WHERE id=?",
            (body.seats, event_id),
        )
        return present(get_event(db, event_id))


@router.delete("/{event_id}", status_code=204, dependencies=[Depends(admin)])
def remove(event_id: int, request: Request):
    with request.app.state.db.connection(write=True) as db:
        get_event(db, event_id)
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
        ("instr(lower(name),lower(?))", name.strip()),
        ("instr(lower(venue),lower(?))", venue.strip()),
        ("category=? COLLATE NOCASE", category.strip()),
        ("instr(lower(name||' '||venue||' '||category||' '||code),lower(?))", q.strip()),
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
