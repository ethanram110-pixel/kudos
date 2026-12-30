"""Dashboard, kudos submission and JSON API (spec: US2-US5, Endpoints)."""

from flask import Blueprint, current_app, flash, g, jsonify, redirect, render_template, request, url_for

from .db import get_db, utcnow
from .security import login_required
from .validation import validate_kudos

bp = Blueprint("main", __name__)


def page_number() -> int:
    try:
        return max(1, int(request.args.get("page", 1)))
    except ValueError:
        return 1


def colleagues(user_id: int):
    return get_db().execute(
        "SELECT id, name FROM users WHERE id <> ? ORDER BY name", (user_id,)
    ).fetchall()


def visible_feed(page: int):
    """One page of visible kudos, newest first, plus whether there's a next page."""
    size = current_app.config["FEED_PAGE_SIZE"]
    rows = get_db().execute(
        """
        SELECT k.id, k.message, k.created_at, g.name AS giver, r.name AS recipient
        FROM kudos k
        JOIN users g ON g.id = k.giver_id
        JOIN users r ON r.id = k.recipient_id
        WHERE k.is_visible = 1
        ORDER BY k.created_at DESC, k.id DESC
        LIMIT ? OFFSET ?
        """,
        (size + 1, (page - 1) * size),
    ).fetchall()
    return rows[:size], len(rows) > size


@bp.route("/")
@login_required
def dashboard():
    page = page_number()
    items, has_next = visible_feed(page)
    return render_template("dashboard.html", colleagues=colleagues(g.user["id"]),
                           feed=items, page=page, has_next=has_next,
                           form={"recipient_id": "", "message": ""})


@bp.route("/kudos", methods=["POST"])
@login_required
def submit_kudos():
    db = get_db()
    check = validate_kudos(db, g.user["id"], request.form.get("recipient_id"),
                           request.form.get("message"))
    if not check.ok:
        for error in check.errors:
            flash(error, "error")
        items, has_next = visible_feed(1)
        return render_template(
            "dashboard.html", colleagues=colleagues(g.user["id"]), feed=items, page=1,
            has_next=has_next,
            form={"recipient_id": request.form.get("recipient_id", ""), "message": check.message},
        ), 400

    db.execute(
        "INSERT INTO kudos (giver_id, recipient_id, message, created_at) VALUES (?, ?, ?, ?)",
        (g.user["id"], check.recipient_id, check.message, utcnow()),
    )
    db.commit()
    current_app.logger.info("Kudos sent: giver=%s recipient=%s", g.user["id"], check.recipient_id)
    flash("Kudos sent!", "success")
    return redirect(url_for("main.dashboard"))


@bp.route("/api/kudos")
def api_kudos():
    if g.user is None:
        return jsonify(error="authentication required"), 401
    page = page_number()
    items, has_next = visible_feed(page)
    return jsonify(items=[dict(row) for row in items], page=page, has_next=has_next)


@bp.route("/api/users")
def api_users():
    if g.user is None:
        return jsonify(error="authentication required"), 401
    return jsonify(users=[dict(row) for row in colleagues(g.user["id"])])
