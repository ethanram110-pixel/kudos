"""Kudos: an internal app for recognising colleagues. See SPECIFICATION.md."""

import logging
import os
from datetime import datetime

from flask import Flask, render_template

from . import db
from .security import init_security

DEFAULT_BLOCKED_WORDS = [
    "idiot", "stupid", "moron", "loser", "dumb", "crap", "damn",
    "shit", "fuck", "bitch", "bastard", "asshole",
]


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-only-change-me"),
        DATABASE=os.path.join(app.instance_path, "kudos.sqlite"),
        MESSAGE_MAX_LENGTH=500,
        DAILY_KUDOS_LIMIT=25,          # per user, rolling 24 hours
        DUPLICATE_WINDOW_HOURS=24,
        FEED_PAGE_SIZE=20,
        ADMIN_PAGE_SIZE=50,
        BLOCKED_WORDS=DEFAULT_BLOCKED_WORDS,
    )
    if test_config:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    db.init_app(app)
    init_security(app)

    @app.template_filter("nicetime")
    def nicetime(value: str) -> str:
        """'2026-12-30T19:53:00+00:00' -> 'Dec 30, 2026 · 19:53 UTC'."""
        try:
            return datetime.fromisoformat(value).strftime("%b %d, %Y · %H:%M UTC")
        except (TypeError, ValueError):
            return value or ""

    from .views import bp as main_bp
    from .admin import bp as admin_bp
    from .auth import bp as auth_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(admin_bp)

    @app.errorhandler(403)
    def forbidden(_e):
        return render_template("error.html", code=403, title="Not allowed",
                               detail="You don't have permission to view this page."), 403

    @app.errorhandler(404)
    def not_found(_e):
        return render_template("error.html", code=404, title="Not found",
                               detail="That page or kudos doesn't exist."), 404

    @app.errorhandler(500)
    def server_error(e):
        app.logger.exception("Unhandled error: %s", e)
        return render_template("error.html", code=500, title="Something went wrong",
                               detail="The error has been logged. Please try again."), 500

    with app.app_context():
        db.init_db(seed=not app.config.get("TESTING", False))

    return app
