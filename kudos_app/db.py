"""Database access: connection handling, schema and demo seed data (spec: Database Schema)."""

import sqlite3
from datetime import datetime, timezone

import click
from flask import current_app, g
from werkzeug.security import generate_password_hash

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL,
    email         TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    is_admin      BOOLEAN NOT NULL DEFAULT 0,
    created_at    TIMESTAMP NOT NULL
);

CREATE TABLE IF NOT EXISTS kudos (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    giver_id              INTEGER NOT NULL REFERENCES users(id),
    recipient_id          INTEGER NOT NULL REFERENCES users(id),
    message               TEXT    NOT NULL CHECK (length(message) BETWEEN 1 AND 500),
    created_at            TIMESTAMP NOT NULL,
    is_visible            BOOLEAN NOT NULL DEFAULT 1,
    moderated_by          INTEGER NULL REFERENCES users(id),
    moderated_at          TIMESTAMP NULL,
    reason_for_moderation TEXT NULL,
    CHECK (giver_id <> recipient_id)
);

CREATE INDEX IF NOT EXISTS idx_kudos_feed  ON kudos (is_visible, created_at);
CREATE INDEX IF NOT EXISTS idx_kudos_giver ON kudos (giver_id, created_at);
"""

DEMO_PASSWORD = "kudos123"
DEMO_USERS = [
    ("Avery Admin", "admin@example.com", True),
    ("Jordan Lee", "jordan@example.com", False),
    ("Priya Patel", "priya@example.com", False),
    ("Sam Chen", "sam@example.com", False),
    ("Maria Garcia", "maria@example.com", False),
]


def utcnow() -> str:
    """Current UTC time as an ISO string (sorts correctly as text)."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_exc=None) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(seed: bool = True) -> None:
    db = get_db()
    db.executescript(SCHEMA)
    if seed and db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        for name, email, is_admin in DEMO_USERS:
            db.execute(
                "INSERT INTO users (name, email, password_hash, is_admin, created_at)"
                " VALUES (?, ?, ?, ?, ?)",
                (name, email, generate_password_hash(DEMO_PASSWORD), is_admin, utcnow()),
            )
    db.commit()


@click.command("init-db")
def init_db_command() -> None:
    """Create the tables and demo users."""
    init_db()
    click.echo(f"Database ready. Demo password for all users: {DEMO_PASSWORD}")


def init_app(app) -> None:
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)
