"""Session user loading, access decorators and CSRF protection (spec: Security)."""

import functools
import secrets

from flask import abort, g, redirect, request, session, url_for

from .db import get_db


def init_security(app) -> None:
    @app.before_request
    def load_user_and_check_csrf():
        user_id = session.get("user_id")
        g.user = None
        if user_id is not None:
            g.user = get_db().execute(
                "SELECT id, name, email, is_admin FROM users WHERE id = ?", (user_id,)
            ).fetchone()
            if g.user is None:          # user removed since login
                session.clear()

        if request.method == "POST":
            sent = request.form.get("csrf_token", "")
            expected = session.get("csrf_token", "")
            if not expected or not secrets.compare_digest(sent, expected):
                abort(400, "Invalid or missing CSRF token")

    @app.context_processor
    def inject_csrf_token():
        return {"csrf_token": get_csrf_token}


def get_csrf_token() -> str:
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return session["csrf_token"]


def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @functools.wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not g.user["is_admin"]:
            abort(403)
        return view(*args, **kwargs)
    return wrapped
