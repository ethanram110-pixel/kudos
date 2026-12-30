"""Admin moderation: hide (soft-delete) and restore kudos (spec: US6)."""

from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, url_for

from .db import get_db, utcnow
from .security import admin_required
from .views import page_number

bp = Blueprint("admin", __name__, url_prefix="/admin")


def get_kudos_or_404(kudos_id: int):
    row = get_db().execute("SELECT id, is_visible FROM kudos WHERE id = ?", (kudos_id,)).fetchone()
    if row is None:
        abort(404)
    return row


@bp.route("/kudos")
@admin_required
def moderation():
    size = current_app.config["ADMIN_PAGE_SIZE"]
    page = page_number()
    rows = get_db().execute(
        """
        SELECT k.id, k.message, k.created_at, k.is_visible, k.moderated_at,
               k.reason_for_moderation, g.name AS giver, r.name AS recipient,
               m.name AS moderator
        FROM kudos k
        JOIN users g ON g.id = k.giver_id
        JOIN users r ON r.id = k.recipient_id
        LEFT JOIN users m ON m.id = k.moderated_by
        ORDER BY k.created_at DESC, k.id DESC
        LIMIT ? OFFSET ?
        """,
        (size + 1, (page - 1) * size),
    ).fetchall()
    return render_template("admin/moderation.html", kudos=rows[:size], page=page,
                           has_next=len(rows) > size)


@bp.route("/kudos/<int:kudos_id>/hide", methods=["POST"])
@admin_required
def hide(kudos_id: int):
    kudos = get_kudos_or_404(kudos_id)
    reason = request.form.get("reason", "").strip()
    if not reason:
        flash("A reason is required to hide a kudos.", "error")
        return redirect(url_for("admin.moderation")), 303
    if len(reason) > 500:
        flash("Please keep the reason under 500 characters.", "error")
        return redirect(url_for("admin.moderation")), 303
    if not kudos["is_visible"]:
        flash(f"Kudos #{kudos_id} is already hidden.", "info")
        return redirect(url_for("admin.moderation"))

    db = get_db()
    db.execute(
        "UPDATE kudos SET is_visible = 0, moderated_by = ?, moderated_at = ?,"
        " reason_for_moderation = ? WHERE id = ?",
        (g.user["id"], utcnow(), reason, kudos_id),
    )
    db.commit()
    current_app.logger.info("Moderation: admin=%s hid kudos=%s reason=%r",
                            g.user["id"], kudos_id, reason)
    flash(f"Kudos #{kudos_id} hidden from the feed.", "success")
    return redirect(url_for("admin.moderation"))


@bp.route("/kudos/<int:kudos_id>/restore", methods=["POST"])
@admin_required
def restore(kudos_id: int):
    get_kudos_or_404(kudos_id)
    db = get_db()
    db.execute(
        "UPDATE kudos SET is_visible = 1, moderated_by = NULL, moderated_at = NULL,"
        " reason_for_moderation = NULL WHERE id = ?",
        (kudos_id,),
    )
    db.commit()
    current_app.logger.info("Moderation: admin=%s restored kudos=%s", g.user["id"], kudos_id)
    flash(f"Kudos #{kudos_id} restored to the feed.", "success")
    return redirect(url_for("admin.moderation"))
