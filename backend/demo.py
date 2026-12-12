"""Local-only sample data. First run dates are relative to the India calendar."""

from datetime import timedelta, timezone

from .auth import hasher
from .inventory import Event, save

IST = timezone(timedelta(hours=5, minutes=30))
# code, name, category, venue, days ahead, hour, minute, INR, seats
SHOWS = [
    ("ECHO", "Echoes Live", "Concert", "Phoenix Arena, Hyderabad", 3, 19, 0, 799, 18),
    (
        "DERBY",
        "Bengaluru vs Mumbai",
        "Sports",
        "Kanteerava Stadium, Bengaluru",
        5,
        18,
        30,
        499,
        240,
    ),
    ("AFTER", "After Hours Comedy", "Comedy", "The Laugh Store, Bengaluru", 6, 20, 0, 599, 8),
    ("SHIFT", "Design Shift", "Conference", "HITEX, Hyderabad", 8, 10, 0, 1299, 86),
    ("STAGE", "The Last Monologue", "Theatre", "Ranga Shankara, Bengaluru", 9, 18, 0, 399, 0),
    ("NEON", "Neon Valley Festival", "Concert", "Palace Grounds, Bengaluru", 12, 18, 0, 1499, 320),
    ("RUN", "Sunrise 10K", "Sports", "Hussain Sagar, Hyderabad", 13, 6, 0, 299, 71),
    ("INDIE", "Indie Sessions", "Concert", "The Humming Tree, Bengaluru", 15, 19, 30, 899, 45),
    ("SUMMIT", "Open Tech Summit", "Conference", "T-Hub, Hyderabad", 16, 9, 30, 0, 142),
    ("BALLET", "Poetry in Motion", "Theatre", "Ravindra Bharathi, Hyderabad", 19, 19, 0, 649, 22),
    ("SAT", "Saturday Night Stand-up", "Comedy", "Chowdiah Hall, Bengaluru", 23, 20, 30, 449, 53),
    ("PRISM", "Prism Soundscape", "Concert", "GMR Arena, Hyderabad", 27, 17, 30, 1199, 190),
]


def seed(app):
    now = app.state.clock().astimezone(IST)
    with app.state.db.connection(write=True) as db:
        if db.execute("SELECT 1 FROM users LIMIT 1").fetchone():
            return
        for email, name, role in [
            ("guest@example.com", "Aarav Rao", "user"),
            ("host@example.com", "Mira Shah", "admin"),
        ]:
            db.execute(
                "INSERT INTO users(email,name,password_hash,role) VALUES (?,?,?,?)",
                (email, name, hasher.hash("Seatly-demo1"), role),
            )
        for code, name, category, venue, days, hour, minute, price, seats in SHOWS:
            starts = (now + timedelta(days=days)).replace(
                hour=hour, minute=minute, second=0, microsecond=0
            )
            save(
                db,
                Event(
                    code=code,
                    name=name,
                    venue=venue,
                    category=category,
                    starts_at=starts,
                    ticket_price=price,
                    seats_available=seats,
                ),
                now,
            )
