"""Run from the repository root with python -m backend.server."""

import argparse
import os
import secrets
import sqlite3
from getpass import getpass
from pathlib import Path

import uvicorn
from fastapi.staticfiles import StaticFiles

from .app import create_app
from .auth import Registration, hasher
from .demo import seed

ROOT = Path(__file__).resolve().parents[1]


def provision(app, email, password):
    account = Registration(email=email, password=password)
    encoded = hasher.hash(account.password)
    with app.state.db.connection(write=True) as db:
        try:
            db.execute(
                "INSERT INTO users(email,name,password_hash,role) VALUES (?,?,?,'admin')",
                (account.email.lower(), "Event Admin", encoded),
            )
        except sqlite3.IntegrityError:
            raise ValueError("Email already registered. Use an unused address.") from None


def build(directory: Path, demo=False):
    filename = "demo.sqlite3" if demo else "seatly.sqlite3"
    secret = (
        secrets.token_urlsafe(48) if demo else os.getenv("SEATLY_SECRET", secrets.token_urlsafe(48))
    )
    app = create_app(directory / filename, secret)
    if demo:
        seed(app)

    @app.get("/api/config")
    def config():
        return {"demo": demo}

    web = ROOT / "frontend" / "dist"
    if web.is_dir():
        app.mount("/", StaticFiles(directory=web, html=True), name="web")
    return app


def main():
    parser = argparse.ArgumentParser(description="Start Seatly on loopback")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--demo", action="store_true", help="Isolated sample data with demo sign-in")
    mode.add_argument(
        "--create-admin", action="store_true", help="Add a new administrator and exit"
    )
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    args = parser.parse_args()
    app = build(args.data, args.demo)
    if args.create_admin:
        try:
            provision(app, input("Email: ").strip(), getpass("Password (8-128 characters): "))
        except ValueError:
            parser.error("Use a valid unused email and a password of 8 to 128 characters.")
        print("Admin created.")
        return
    uvicorn.run(app, host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
