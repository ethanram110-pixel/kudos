"""Kudos submission rules (spec: US3, US4 and Edge Cases Considered)."""

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from flask import current_app


@dataclass
class KudosCheck:
    recipient_id: int | None = None
    message: str = ""
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def normalise(message: str) -> str:
    """Lowercase and collapse whitespace, for duplicate detection."""
    return " ".join(message.lower().split())


def contains_blocked_word(message: str, blocked_words) -> bool:
    """Whole-word, case-insensitive match ('class' does not match 'ass')."""
    words = set(re.findall(r"[a-z']+", message.lower()))
    return any(w in words for w in blocked_words)


def validate_kudos(db, giver_id: int, recipient_raw: str | None, message_raw: str | None,
                   now: datetime | None = None) -> KudosCheck:
    cfg = current_app.config
    now = now or datetime.now(timezone.utc)
    check = KudosCheck(message=(message_raw or "").strip())

    # Recipient: present, a valid user, and not the giver.
    try:
        check.recipient_id = int(recipient_raw or "")
    except ValueError:
        check.errors.append("Please choose a colleague to send kudos to.")
    else:
        if check.recipient_id == giver_id:
            check.errors.append("You can't send kudos to yourself.")
        elif db.execute("SELECT 1 FROM users WHERE id = ?", (check.recipient_id,)).fetchone() is None:
            check.errors.append("That colleague couldn't be found.")

    # Message: length and content.
    max_len = cfg["MESSAGE_MAX_LENGTH"]
    if not check.message:
        check.errors.append("Please write a message.")
    elif len(check.message) > max_len:
        check.errors.append(f"Messages can be at most {max_len} characters "
                            f"(yours is {len(check.message)}).")
    elif contains_blocked_word(check.message, cfg["BLOCKED_WORDS"]):
        check.errors.append("Your message contains language that isn't allowed. "
                            "Please keep kudos respectful.")

    if check.errors:
        return check

    # Abuse controls: daily limit and duplicates, both over a rolling window.
    day_ago = (now - timedelta(hours=24)).isoformat(timespec="seconds")
    sent_today = db.execute(
        "SELECT COUNT(*) FROM kudos WHERE giver_id = ? AND created_at >= ?",
        (giver_id, day_ago),
    ).fetchone()[0]
    if sent_today >= cfg["DAILY_KUDOS_LIMIT"]:
        check.errors.append(f"You've reached the limit of {cfg['DAILY_KUDOS_LIMIT']} kudos "
                            "in 24 hours. Please try again later.")
        return check

    window_start = (now - timedelta(hours=cfg["DUPLICATE_WINDOW_HOURS"])).isoformat(timespec="seconds")
    recent = db.execute(
        "SELECT message FROM kudos WHERE giver_id = ? AND recipient_id = ? AND created_at >= ?",
        (giver_id, check.recipient_id, window_start),
    ).fetchall()
    if any(normalise(row["message"]) == normalise(check.message) for row in recent):
        check.errors.append("You've already sent this kudos to this colleague recently.")

    return check
