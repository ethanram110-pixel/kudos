# Kudos System Specification (DRAFT v1, AI-generated, pending architect review)

**Prompt:** Create a feature for our internal web app that allows users to give 'kudos' to their colleagues. A user should be able to select another user from a list, write a short message of appreciation, and submit it. There should also be a public feed on the main dashboard where all recently submitted kudos are visible.

## Functional Requirements

### User Stories
1. As a user, I can log in so that kudos are attributed to me.
2. As a user, I can select a colleague from a dropdown list of active users.
3. As a user, I can write a message of appreciation (1-500 characters).
4. As a user, I can submit the kudos, which is stored in the database.
5. As a user, I can view a feed of recent kudos on the dashboard, newest first.

### Acceptance Criteria
- US1: Unauthenticated users are redirected to login; wrong credentials show an error.
- US2: The list shows all active users except the logged-in user, sorted by name.
- US3: Empty or over-500-character messages are rejected with a clear error.
- US4: On success the user sees a confirmation and the kudos appears at the top of the feed.
- US5: The feed shows giver, recipient, message and relative time; 20 items per page.
- The UI works on mobile, tablet and desktop.

## Technical Design

### Stack
Python 3 + Flask, SQLite, server-rendered HTML (Jinja) with responsive CSS. pytest for tests.

### Database Schema
**users**: id (PK), name, email (unique), password_hash, created_at
**kudos**: id (PK), giver_id (FK users.id), recipient_id (FK users.id), message (TEXT, ≤500), created_at (indexed)

### API Endpoints
| Method | Path | Purpose |
|---|---|---|
| GET/POST | /login | Log in |
| POST | /logout | Log out |
| GET | / | Dashboard: kudos form + feed |
| POST | /kudos | Submit kudos |
| GET | /api/kudos?page=N | Feed as JSON (paginated) |
| GET | /api/users | Selectable colleagues as JSON |

### Frontend Components
Layout (nav, flash messages) → Dashboard → KudosForm (recipient dropdown, message box with character counter) + KudosFeed (KudosCard list, pagination).

### Security
Session auth with hashed passwords; CSRF token on all forms; output escaped by Jinja; parameterized SQL only.

### Performance
Index on kudos.created_at; paginated feed (20 per page).

### Error Handling and Logging
Validation errors shown inline; unexpected errors return a friendly 500 page and are logged with stack traces.

## Implementation Plan
1. Project setup, config, database schema and seed users
2. Authentication (login/logout, login_required) - depends on 1
3. Kudos submission with validation - depends on 2
4. Dashboard feed with pagination - depends on 3
5. JSON API endpoints - depends on 3, 4
6. Responsive styling
7. Tests for each story; README with run instructions

## Testing Strategy
pytest with Flask test client and a temporary database: auth, validation, submission, feed order and pagination.

## Deployment
Runs locally with `flask run`; production would use a WSGI server, a managed database and company SSO.
