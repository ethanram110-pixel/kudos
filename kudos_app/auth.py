"""Login and logout (spec: US1)."""

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from .db import get_db

bp = Blueprint("auth", __name__)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user is not None:
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute(
            "SELECT id, password_hash FROM users WHERE lower(email) = ?", (email,)
        ).fetchone()

        if user is None or not check_password_hash(user["password_hash"], password):
            # Same message either way, so we don't reveal which emails exist.
            flash("Invalid email or password.", "error")
            return render_template("login.html", email=email), 401

        csrf = session.get("csrf_token")
        session.clear()                 # prevent session fixation
        session["user_id"] = user["id"]
        if csrf:
            session["csrf_token"] = csrf

        next_url = request.args.get("next", "")
        if not next_url.startswith("/") or next_url.startswith("//"):
            next_url = url_for("main.dashboard")   # only allow local redirects
        return redirect(next_url)

    return render_template("login.html", email="")


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You've been logged out.", "info")
    return redirect(url_for("auth.login"))
