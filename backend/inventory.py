import sqlite3
from datetime import UTC
from decimal import Decimal
from typing import Annotated

from fastapi import HTTPException, Path
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator

ResourceId = Annotated[int, Path(ge=1, le=2**63 - 1)]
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


def reserved(db, event_id):
    return db.execute(
        """SELECT COALESCE(SUM(tickets),0) FROM bookings
                        WHERE event_id=? AND status='confirmed'""",
        (event_id,),
    ).fetchone()[0]


def check_capacity(db, event_id, available):
    # The venue limit includes sold tickets, which may still be returned.
    if available + reserved(db, event_id) > 1000000:
        raise HTTPException(422, "Maximum capacity including confirmed tickets is 1,000,000")
