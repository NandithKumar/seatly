PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'user' CHECK(role IN ('user','admin'))
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY,
    code TEXT NOT NULL COLLATE NOCASE UNIQUE,
    name TEXT NOT NULL,
    venue TEXT NOT NULL,
    category TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    price_paise INTEGER NOT NULL CHECK(price_paise >= 0),
    seats_available INTEGER NOT NULL CHECK(seats_available >= 0),
    version INTEGER NOT NULL DEFAULT 1,
    archived INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS upcoming ON events(archived, starts_at);

CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id),
    event_id INTEGER NOT NULL REFERENCES events(id),
    tickets INTEGER NOT NULL CHECK (tickets >= 1),
    unit_paise INTEGER NOT NULL CHECK (unit_paise >= 0),
    total_paise INTEGER NOT NULL CHECK (total_paise = tickets * unit_paise),
    booked_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'confirmed' CHECK (status IN ('confirmed','cancelled')),
    cancelled_at TEXT,
    retry_key TEXT,
    UNIQUE (user_id, retry_key)
);
CREATE INDEX IF NOT EXISTS user_history ON bookings(user_id, id DESC);
CREATE INDEX IF NOT EXISTS confirmed_seats ON bookings(event_id, status);
