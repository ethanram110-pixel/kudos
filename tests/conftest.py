import pytest
from werkzeug.security import generate_password_hash

from kudos_app import create_app
from kudos_app.db import get_db, utcnow

PASSWORD = "testpass"


@pytest.fixture
def app(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "test.sqlite"),
                      "SECRET_KEY": "test"})
    with app.app_context():
        db = get_db()
        for name, email, is_admin in [("Admin", "admin@test.com", 1),
                                      ("Alice", "alice@test.com", 0),
                                      ("Bob", "bob@test.com", 0)]:
            db.execute("INSERT INTO users (name, email, password_hash, is_admin, created_at)"
                       " VALUES (?, ?, ?, ?, ?)",
                       (name, email, generate_password_hash(PASSWORD), is_admin, utcnow()))
        db.commit()
    return app


@pytest.fixture
def client(app):
    return app.test_client()


def csrf(client) -> str:
    client.get("/login")
    with client.session_transaction() as sess:
        return sess["csrf_token"]


def login(client, email, password=PASSWORD):
    return client.post("/login", data={"email": email, "password": password,
                                       "csrf_token": csrf(client)})


def user_id(app, email) -> int:
    with app.app_context():
        return get_db().execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()["id"]


def send(client, recipient_id, message):
    return client.post("/kudos", data={"recipient_id": str(recipient_id), "message": message,
                                       "csrf_token": csrf(client)})
