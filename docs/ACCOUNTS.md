# Accounts and sessions

Code: `backend/app/api/routes/auth.py`, `backend/app/api/deps.py`, `backend/app/api/session.py`, `backend/app/core/security.py`; frontend `frontend/src/auth/`.

## What needs a login
Every route of the working app: videos, incidents, photographs, encroachment findings and sites, reports, the map and the statistics. Without a valid session they answer `401 Log in to continue.`

Open without a login:
- `GET /api/health`
- `/api/auth/*` (sign-up and log-in)
- `GET /api/public/overview`: the landing page's summary figures, the five latest report numbers and one featured site with a trimmed list of its findings
- `GET /api/public/featured/photo`: that site's photograph and nothing else. The `?v=<photo id>` in its address only changes the address when the featured photo changes, so browsers never show a cached copy of the previous one; the route ignores it and cannot serve any other photograph.

The featured site is `FEATURED_SITE_ID` (otherwise the worst open critical or high site); `FEATURED_CREDIT` adds the photograph's credit under it.

## Routes
| Route | Purpose |
|---|---|
| `POST /api/auth/signup` | create an account (name, email, password, optional designation and railway division) |
| `POST /api/auth/login` | log in; sets the session cookie |
| `POST /api/auth/logout` | end the session on every device |
| `GET /api/auth/me`, `PATCH /api/auth/me` | read or edit the profile |
| `POST /api/auth/me/password` | change the password |
| `GET /api/auth/me/activity` | the user's uploads and site status changes |

## Passwords
Argon2 hashes (`pwdlib`), 8 to 128 characters; emails are stored lower-case. For an unknown email a dummy hash is checked, so response time does not reveal which emails have accounts.

## Sign-up and log-in answers
- Sign-up answers the same (`202`, one message) whether or not the email is already registered, does the same work either way, and never logs anyone in. The person logs in next.
- A wrong email or password gets one message for both. After `LOGIN_MAX_FAILURES` (5) failures an email is locked for `LOGIN_LOCKOUT_MIN` (15) minutes.
- Remaining limit: someone who signs up with a taken email and then cannot log in may guess that it was taken. Closing that completely needs email verification, which needs a mail server.

## Sessions
- A log-in gives a signed token (JWT, HS256, algorithm pinned; `sub`, `exp`, `ver` and `auth` required) in an `httpOnly`, `SameSite=Lax` cookie, `Secure` when `COOKIE_SECURE=true`. An `Authorization: Bearer` header is also accepted, for scripts and tests.
- A session ends after `SESSION_IDLE_MIN` (30) minutes without activity. A request made in the second half of that time gets a fresh token, up to `SESSION_MAX_HOURS` (8) after logging in.
- Each account has a session version inside every token. Logging out or changing the password raises it, so every earlier token, including a stolen copy, stops working at once. After a password change the current session continues with a new token.
- `SECRET_KEY` signs the tokens. Without it a random key is made at start-up and every session ends when the server restarts.

## Attribution
Photographs (`media.uploaded_by`) and videos (`videos.uploaded_by`) record who uploaded them; every site status change records the user's name and id (`site_history.actor`, `site_history.actor_id`).

## Roles
There are none: every signed-up user can use the whole application. Roles (viewer, officer, administrator) are future work.
