PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS seats;
DROP TABLE IF EXISTS reservations;
DROP TABLE IF EXISTS flights;
DROP TABLE IF EXISTS users;

CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    frequent_no TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    address TEXT,
    phone TEXT,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    miles INTEGER DEFAULT 0
);

CREATE TABLE flights (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    flight_no TEXT UNIQUE NOT NULL,
    depart_city TEXT NOT NULL,
    arrive_city TEXT NOT NULL,
    depart_datetime TEXT NOT NULL,
    arrive_datetime TEXT NOT NULL,
    miles INTEGER NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('In Flight','At the gate','Delayed','On Time'))
);

CREATE TABLE reservations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    flight_out_id INTEGER NOT NULL REFERENCES flights(id) ON DELETE CASCADE,
    flight_return_id INTEGER NOT NULL REFERENCES flights(id) ON DELETE CASCADE,
    passengers INTEGER NOT NULL,
    total_cost REAL NOT NULL,
    paid_by TEXT NOT NULL CHECK(paid_by IN ('miles','card')),
    created_at TEXT NOT NULL
);

CREATE TABLE seats (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    flight_id INTEGER NOT NULL REFERENCES flights(id) ON DELETE CASCADE,
    seat_label TEXT NOT NULL,
    is_reserved INTEGER NOT NULL DEFAULT 0,
    reservation_id INTEGER REFERENCES reservations(id) ON DELETE SET NULL
);
