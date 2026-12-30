"""Tests mapped to SPECIFICATION.md user stories (US1-US6) and edge cases."""

from datetime import datetime, timedelta, timezone

from conftest import csrf, login, send, user_id
from kudos_app.db import get_db


def kudos_rows(app):
    with app.app_context():
        return get_db().execute("SELECT * FROM kudos ORDER BY id").fetchall()


# ---------- US1: authentication ----------

def test_dashboard_requires_login(client):
    resp = client.get("/")
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]


def test_login_success_and_failure(client):
    bad = login(client, "alice@test.com", "wrong")
    assert bad.status_code == 401 and b"Invalid email or password" in bad.data
    assert login(client, "alice@test.com").status_code == 302
    assert client.get("/").status_code == 200


def test_post_without_csrf_token_is_rejected(client, app):
    login(client, "alice@test.com")
    resp = client.post("/kudos", data={"recipient_id": user_id(app, "bob@test.com"),
                                       "message": "Thanks!"})
    assert resp.status_code == 400
    assert kudos_rows(app) == []


# ---------- US2: colleague list ----------

def test_colleague_list_excludes_self(client):
    login(client, "alice@test.com")
    names = [u["name"] for u in client.get("/api/users").get_json()["users"]]
    assert names == ["Admin", "Bob"]


# ---------- US3/US4: submission and validation ----------

def test_submit_kudos_appears_in_feed(client, app):
    login(client, "alice@test.com")
    resp = send(client, user_id(app, "bob@test.com"), "  Thanks for the great demo!  ")
    assert resp.status_code == 302
    feed = client.get("/api/kudos").get_json()["items"]
    assert feed[0]["message"] == "Thanks for the great demo!"   # trimmed
    assert feed[0]["giver"] == "Alice" and feed[0]["recipient"] == "Bob"


def test_message_length_rules(client, app):
    login(client, "alice@test.com")
    bob = user_id(app, "bob@test.com")
    assert b"Please write a message" in send(client, bob, "   ").data
    assert b"at most 500 characters" in send(client, bob, "x" * 501).data
    assert send(client, bob, "x" * 500).status_code == 302
    assert len(kudos_rows(app)) == 1


def test_self_kudos_rejected_on_server(client, app):
    login(client, "alice@test.com")
    resp = send(client, user_id(app, "alice@test.com"), "Go me")
    assert resp.status_code == 400 and b"to yourself" in resp.data


def test_unknown_or_missing_recipient_rejected(client):
    login(client, "alice@test.com")
    assert b"couldn" in send(client, 9999, "Hi").data
    assert b"Please choose a colleague" in send(client, "", "Hi").data


def test_blocked_words_rejected_whole_word_only(client, app):
    login(client, "alice@test.com")
    bob = user_id(app, "bob@test.com")
    resp = send(client, bob, "You are an IDIOT")
    assert resp.status_code == 400 and b"isn&#39;t allowed" in resp.data
    # Words that merely contain a blocked word ('scrapbook' has 'crap') are fine.
    assert send(client, bob, "Loved your scrapbook idea!").status_code == 302


def test_duplicate_within_24h_rejected(client, app):
    login(client, "alice@test.com")
    bob = user_id(app, "bob@test.com")
    assert send(client, bob, "Thanks for the help").status_code == 302
    resp = send(client, bob, "  thanks   FOR the help ")      # case/spacing ignored
    assert resp.status_code == 400 and b"already sent this kudos" in resp.data
    # Same message to a different colleague is allowed.
    assert send(client, user_id(app, "admin@test.com"), "Thanks for the help").status_code == 302


def test_duplicate_allowed_after_24h(client, app):
    login(client, "alice@test.com")
    bob = user_id(app, "bob@test.com")
    send(client, bob, "Thanks for the help")
    old = (datetime.now(timezone.utc) - timedelta(hours=25)).isoformat(timespec="seconds")
    with app.app_context():
        get_db().execute("UPDATE kudos SET created_at = ?", (old,))
        get_db().commit()
    assert send(client, bob, "Thanks for the help").status_code == 302


def test_daily_limit(client, app):
    app.config["DAILY_KUDOS_LIMIT"] = 3
    login(client, "alice@test.com")
    bob = user_id(app, "bob@test.com")
    for i in range(3):
        assert send(client, bob, f"Thanks #{i}").status_code == 302
    resp = send(client, bob, "Thanks #4")
    assert resp.status_code == 400 and b"limit of 3 kudos" in resp.data


def test_html_is_escaped(client, app):
    login(client, "alice@test.com")
    send(client, user_id(app, "bob@test.com"), "<script>alert(1)</script> thanks")
    page = client.get("/").data
    assert b"<script>alert(1)</script>" not in page
    assert b"&lt;script&gt;" in page


# ---------- US5: feed ----------

def test_feed_newest_first_and_paginated(client, app):
    app.config["FEED_PAGE_SIZE"] = 2
    app.config["DAILY_KUDOS_LIMIT"] = 100
    login(client, "alice@test.com")
    bob = user_id(app, "bob@test.com")
    for i in range(3):
        send(client, bob, f"Kudos {i}")
    page1 = client.get("/api/kudos?page=1").get_json()
    page2 = client.get("/api/kudos?page=2").get_json()
    assert [k["message"] for k in page1["items"]] == ["Kudos 2", "Kudos 1"]
    assert page1["has_next"] is True
    assert [k["message"] for k in page2["items"]] == ["Kudos 0"] and page2["has_next"] is False


def test_api_requires_login(client):
    assert client.get("/api/kudos").status_code == 401


# ---------- US6: admin moderation ----------

def make_kudos(client, app):
    login(client, "alice@test.com")
    send(client, user_id(app, "bob@test.com"), "Nice work")
    client.post("/logout", data={"csrf_token": csrf(client)})
    return kudos_rows(app)[0]["id"]


def test_non_admin_cannot_moderate(client, app):
    kudos_id = make_kudos(client, app)
    login(client, "bob@test.com")
    assert client.get("/admin/kudos").status_code == 403
    resp = client.post(f"/admin/kudos/{kudos_id}/hide",
                       data={"reason": "x", "csrf_token": csrf(client)})
    assert resp.status_code == 403
    assert kudos_rows(app)[0]["is_visible"] == 1


def test_hide_requires_reason(client, app):
    kudos_id = make_kudos(client, app)
    login(client, "admin@test.com")
    client.post(f"/admin/kudos/{kudos_id}/hide", data={"reason": "  ", "csrf_token": csrf(client)})
    assert kudos_rows(app)[0]["is_visible"] == 1


def test_hide_records_audit_and_removes_from_feed(client, app):
    kudos_id = make_kudos(client, app)
    login(client, "admin@test.com")
    client.post(f"/admin/kudos/{kudos_id}/hide",
                data={"reason": "Inside joke, not appropriate", "csrf_token": csrf(client)})
    row = kudos_rows(app)[0]
    assert row["is_visible"] == 0
    assert row["moderated_by"] == user_id(app, "admin@test.com")
    assert row["moderated_at"] is not None
    assert row["reason_for_moderation"] == "Inside joke, not appropriate"
    assert client.get("/api/kudos").get_json()["items"] == []
    assert b"Nice work" not in client.get("/").data
    assert b"Nice work" in client.get("/admin/kudos").data      # still visible to admins


def test_restore_returns_kudos_to_feed(client, app):
    kudos_id = make_kudos(client, app)
    login(client, "admin@test.com")
    client.post(f"/admin/kudos/{kudos_id}/hide", data={"reason": "Mistake", "csrf_token": csrf(client)})
    client.post(f"/admin/kudos/{kudos_id}/restore", data={"csrf_token": csrf(client)})
    row = kudos_rows(app)[0]
    assert row["is_visible"] == 1 and row["moderated_by"] is None
    assert row["reason_for_moderation"] is None
    assert len(client.get("/api/kudos").get_json()["items"]) == 1


def test_moderating_missing_kudos_returns_404(client):
    login(client, "admin@test.com")
    resp = client.post("/admin/kudos/999/hide", data={"reason": "x", "csrf_token": csrf(client)})
    assert resp.status_code == 404
