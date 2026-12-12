from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from . import auth, bookings, events, reports
from .database import Database


def utc_now():
    return datetime.now(UTC)


def create_app(path: Path, secret: str, clock=utc_now):
    if len(secret) < 32:
        raise ValueError("Set SEATLY_SECRET to a random value of at least 32 characters")
    app = FastAPI(title="Seatly", version="1.0")
    app.state.secret = secret
    app.state.clock = clock
    app.state.db = Database(path)
    app.include_router(auth.router)
    app.include_router(events.router)
    app.include_router(bookings.router)
    app.include_router(reports.router)

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request, exc):
        # Never echo the submitted value. A failed request may contain passwords.
        first = exc.errors()[0]
        field = ".".join(str(i) for i in first["loc"][1:]) or "request"
        return JSONResponse({"detail": f"{field}: {first['msg']}"}, status_code=422)

    return app
