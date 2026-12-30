# Kudos

An internal employee-portal feature for recognising colleagues. Users pick a colleague, write a short message of appreciation, and it appears in a public feed on the dashboard. Administrators can hide inappropriate kudos, with a required reason and a full audit trail.

Built with **spec-driven development**. The AI-generated first draft is in [`docs/SPEC_DRAFT_v1_AI.md`](docs/SPEC_DRAFT_v1_AI.md). The architect-refined, approved specification the code was built from is [`SPECIFICATION.md`](SPECIFICATION.md). Its "Architect review" table lists every change made to the draft: admin moderation, the `is_visible` and audit fields, the word filter, the daily limit, duplicate protection and the server-side self-kudos check.

## Features
- Login (demo users) with hashed passwords and CSRF protection
- Give kudos: choose a colleague from a list, write a message of 1-500 characters with a live counter
- Dashboard feed of visible kudos, newest first, paginated
- Abuse controls:
  - blocked-word filter
  - 25 kudos per user per rolling 24 hours
  - duplicate block (same message to the same person within 24 hours)
  - no self-kudos
- Admin moderation: hide with a required reason (soft delete), restore, audit fields recorded
- JSON API: `/api/kudos?page=N` and `/api/users`
- Responsive layout for mobile, tablet and desktop

## Run it locally
```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
flask --app kudos_app init-db
flask --app kudos_app run
```
Open http://127.0.0.1:5000 and log in with one of these demo accounts (password `kudos123` for both):
- `admin@example.com` (admin)
- `jordan@example.com` (regular user)

## Run the tests
```bash
pytest
```
There are 20 tests, mapped to the user stories (US1-US6) and edge cases in the spec.

## Project structure
```
kudos_app/
  __init__.py      app factory, config, error pages
  db.py            schema, connection, demo seed data
  security.py      session user, login/admin decorators, CSRF
  auth.py          login / logout
  validation.py    kudos rules (length, self, filter, limit, duplicates)
  views.py         dashboard, submit, JSON API
  admin.py         moderation: hide / restore
  templates/       Jinja templates
  static/style.css responsive styles
tests/             pytest suite
docs/              AI draft spec and screenshots
SPECIFICATION.md   approved requirements and technical design
```

## Screenshots
| Dashboard (blocked message) | Admin moderation | Mobile |
|---|---|---|
| ![Dashboard](docs/screenshots/kudos_desktop.png) | ![Admin](docs/screenshots/kudos_admin.png) | ![Mobile](docs/screenshots/kudos_mobile.png) |

## Production notes
- Replace the local login with company SSO.
- Set `SECRET_KEY` from the environment.
- Run under Gunicorn behind the portal's proxy.
- Move to PostgreSQL.
- Manage the blocked-word list as configuration.
