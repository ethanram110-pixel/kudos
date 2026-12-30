# Kudos System Specification

**Status:** Approved for implementation (v2, refined by the architect from AI draft v1)

**Original request:** "We need a way for people to give kudos to each other."

**Initial prompt:** Create a feature for our internal web app that allows users to give 'kudos' to their colleagues. A user should be able to select another user from a list, write a short message of appreciation, and submit it. There should also be a public feed on the main dashboard where all recently submitted kudos are visible.

## Architect review: changes from draft v1

The AI draft covered submitting kudos and showing the feed, but had no moderation or abuse controls. I made these decisions:

| Area | Decision | Why |
|---|---|---|
| Admin moderation | New user story: admins can hide (soft-delete) inappropriate kudos and restore them | A public feed needs a way to remove harmful content |
| Removal behaviour | Hide, don't hard-delete: the record stays, with who hid it, when and why | Keeps an audit trail for HR or disputes; mistakes can be undone |
| Reason required | An admin must give a reason to hide a kudos | Accountability for moderation decisions |
| Offensive content | A word filter blocks the submission with a polite error | Stops obvious abuse before it is ever public |
| Spam | Limit of 25 kudos per user per rolling 24 hours | Stops flooding the feed without blocking genuine use |
| Duplicates | The same giver, recipient and message within 24 hours is rejected | Stops double-click double-posts and copy-paste spam |
| Self-kudos | Enforced on the server, not only hidden in the dropdown | The UI alone can be bypassed |
| Schema | Added `is_visible`, `moderated_by`, `moderated_at` and `reason_for_moderation` to `kudos`, and `is_admin` to `users` | Supports the moderation features above |

## Functional Requirements

### User Stories
1. As a user, I can log in so that kudos are attributed to me.
2. As a user, I can select a colleague from a dropdown list of users.
3. As a user, I can write a message of appreciation (1-500 characters).
4. As a user, I can submit the kudos, which is stored in the database.
5. As a user, I can view a feed of recent kudos on the dashboard, newest first.
6. **As an administrator, I can hide (soft-delete) an inappropriate kudos with a reason, and restore it if it was hidden by mistake.**

### Acceptance Criteria
- **US1:** Unauthenticated users are redirected to login. Wrong credentials show an error and do not reveal which field was wrong.
- **US2:** The list shows all users except the logged-in user, sorted by name.
- **US3:** Messages are trimmed of surrounding whitespace. An empty message or one over 500 characters is rejected with a clear error.
- **US4:**
  - On success the user sees a confirmation and the kudos appears at the top of the feed.
  - The submission is rejected with a clear error if:
    - the recipient is missing, doesn't exist or is the giver;
    - the message contains a blocked word;
    - the giver has already sent 25 kudos in the last 24 hours;
    - the same giver sent the same message to the same recipient in the last 24 hours (case and spacing ignored).
  - The user's typed message is kept in the form after an error.
- **US5:** The feed shows only visible kudos (`is_visible = true`), with giver, recipient, message and time, 20 per page, newest first.
- **US6:**
  - Only admins can open the moderation page. Other users get 403 Forbidden.
  - The page lists all kudos, including hidden ones, with their status.
  - Hiding requires a non-empty reason. It sets `is_visible = false` and records `moderated_by`, `moderated_at` and `reason_for_moderation`.
  - A hidden kudos disappears from the feed and the API immediately.
  - Restoring sets `is_visible = true` and clears the moderation fields.
  - Every hide and restore is written to the application log.
- **All screens:** usable on mobile, tablet and desktop.

### Edge Cases Considered
| Case | Handling |
|---|---|
| Double-click or resubmit | Duplicate rule rejects the second copy |
| Spam flooding | 25 per rolling 24 hours per user |
| Offensive language | Blocked-word filter (whole words, case-insensitive) |
| Disguised offensive words (e.g. symbols in place of letters) | Not caught by the filter. Admin hide is the backstop |
| Self-kudos | Rejected on the server |
| Forged form posts | CSRF token required on every POST |
| HTML or script in a message | Stored as text and escaped on output |
| Deleted or unknown recipient ID | Rejected as invalid recipient |
| Admin hides by mistake | Restore action |

## Technical Design

### Stack
Python 3 + Flask, SQLite (standard library `sqlite3`), server-rendered Jinja templates with responsive CSS, pytest for tests.

### Database Schema
**users**
| Field | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| name | TEXT NOT NULL | |
| email | TEXT NOT NULL UNIQUE | |
| password_hash | TEXT NOT NULL | Werkzeug hash |
| is_admin | BOOLEAN NOT NULL DEFAULT 0 | Moderation access |
| created_at | TIMESTAMP NOT NULL | |

**kudos**
| Field | Type | Notes |
|---|---|---|
| id | INTEGER PK | |
| giver_id | INTEGER NOT NULL FK users.id | |
| recipient_id | INTEGER NOT NULL FK users.id | CHECK giver_id <> recipient_id |
| message | TEXT NOT NULL | 1-500 characters |
| created_at | TIMESTAMP NOT NULL | |
| **is_visible** | **BOOLEAN NOT NULL DEFAULT 1** | False = hidden by an admin |
| **moderated_by** | **INTEGER NULL FK users.id** | Admin who hid it |
| **moderated_at** | **TIMESTAMP NULL** | When it was hidden |
| **reason_for_moderation** | **TEXT NULL** | Required when hiding |

**Indexes:** `(is_visible, created_at)` for the feed; `(giver_id, created_at)` for the daily-limit and duplicate checks.

### Endpoints
| Method | Path | Access | Purpose |
|---|---|---|---|
| GET/POST | /login | Public | Log in |
| POST | /logout | User | Log out |
| GET | / | User | Dashboard: kudos form + feed (`?page=N`) |
| POST | /kudos | User | Submit kudos (validated as above) |
| GET | /api/kudos?page=N | User | Visible kudos as JSON: `{items, page, has_next}` |
| GET | /api/users | User | Selectable colleagues as JSON |
| GET | /admin/kudos | Admin | Moderation page (all kudos and status) |
| POST | /admin/kudos/<id>/hide | Admin | Hide with `reason` (required) |
| POST | /admin/kudos/<id>/restore | Admin | Restore |

### Frontend Components
Layout (nav with admin link for admins, flash messages) → **Dashboard** → KudosForm (recipient dropdown, message box with live character counter) + KudosFeed (KudosCard list, pagination) → **AdminModeration** (kudos table with status, hide form with required reason, restore button).

### Security
- Session authentication with hashed passwords; `login_required` and `admin_required` decorators.
- CSRF token on every POST.
- Parameterized SQL only.
- Jinja auto-escaping for all user content.
- Authorization checks on the server for every admin route.

### Performance
Paginated feed (20 per page); indexes above; the feed query filters on `is_visible` through the index. Caching isn't needed at this scale, but the JSON feed is ready for a short cache if traffic grows.

### Error Handling and Logging
- Validation errors are shown inline, without a crash.
- 403 and 404 pages are friendly.
- Unexpected errors show a 500 page and are logged with stack traces.
- Moderation actions are logged with the admin, kudos ID and reason.

## Implementation Plan
1. Project setup, config, schema and seed users (one admin) - no dependencies
2. Authentication and access decorators - depends on 1
3. Kudos submission and validation rules (length, self, filter, limit, duplicates) - depends on 2
4. Dashboard feed with pagination and visibility filter - depends on 3
5. JSON API endpoints - depends on 3, 4
6. Admin moderation page with hide and restore - depends on 2, 4
7. Responsive styling - depends on 4, 6
8. Tests for every user story and edge case; README - runs alongside each step

## Testing Strategy
pytest with the Flask test client and a fresh temporary database for each test. It covers:
- login
- every validation rule
- feed order, pagination and visibility
- the JSON API
- admin-only access (403 for other users)
- hide with and without a reason, restore, and hidden kudos leaving the feed

## Deployment Considerations
- Runs locally with `flask run` for the demo.
- Production would use Gunicorn behind the portal's reverse proxy.
- Production would move to a managed database (e.g. PostgreSQL; the schema ports directly).
- Company SSO would replace local passwords.
- The secret key would come from an environment variable.
- The blocked-word list would be managed as configuration.
