"""Passwords and login tokens.

Passwords are hashed with Argon2 (pwdlib); the plain text is never stored or
logged. A login gives a signed token (JWT, HS256) that names the user and the
account's session version, and expires after config.SESSION_IDLE_MIN. Each
request made in the second half of that time gets a fresh token, so an active
user stays logged in, up to config.SESSION_MAX_HOURS after logging in. Logging
out or changing the password raises the version, which ends every older token.
The token travels in an httpOnly cookie, so page scripts cannot read it; an
`Authorization: Bearer` header is also accepted for scripts and tests.
"""

import logging
import secrets
import threading
import time
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.core import config

logger = logging.getLogger(__name__)

_hasher = PasswordHash.recommended()
_ALGORITHM = "HS256"

if config.SECRET_KEY:
    _SECRET = config.SECRET_KEY
else:
    _SECRET = secrets.token_urlsafe(48)
    logger.warning("SECRET_KEY is not set: using a temporary key, so logins end when the server restarts.")

# Hash of a random password: verifying against it when the email is unknown
# takes as long as a real check, so the response time does not reveal which
# emails have accounts.
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, hashed: str | None) -> bool:
    if not hashed:
        _hasher.verify(password, _DUMMY_HASH)
        return False
    try:
        return _hasher.verify(password, hashed)
    except Exception:   # malformed hash in the database: treat as a wrong password
        return False


def create_token(user_id: str, version: int, auth_time: datetime | None = None,
                 now: datetime | None = None) -> str:
    """A token for `user_id` at session `version`. `auth_time` is when the user
    logged in; a renewed token keeps it, so renewals stop SESSION_MAX_HOURS
    after the login."""
    now = now or datetime.now(UTC)
    auth_time = auth_time or now
    expires = min(now + timedelta(minutes=config.SESSION_IDLE_MIN),
                  auth_time + timedelta(hours=config.SESSION_MAX_HOURS))
    payload = {"sub": user_id, "ver": version, "iat": now, "exp": expires, "auth": int(auth_time.timestamp())}
    return jwt.encode(payload, _SECRET, algorithm=_ALGORITHM)


class TokenExpired(Exception):
    pass


class TokenInvalid(Exception):
    pass


def read_token(token: str) -> dict:
    """The token's claims (sub, ver, exp, auth). Raises TokenExpired or TokenInvalid."""
    try:
        claims = jwt.decode(token, _SECRET, algorithms=[_ALGORITHM],
                            options={"require": ["sub", "exp", "ver", "auth"]})
    except jwt.ExpiredSignatureError as e:
        raise TokenExpired from e
    except jwt.InvalidTokenError as e:
        raise TokenInvalid from e
    if not isinstance(claims.get("ver"), int) or not isinstance(claims.get("auth"), int):
        raise TokenInvalid
    return claims


def needs_renewal(claims: dict, now: datetime | None = None) -> bool:
    """True when less than half the idle time is left and the session may still
    be extended (it is not yet at SESSION_MAX_HOURS since the login)."""
    now = now or datetime.now(UTC)
    expires = datetime.fromtimestamp(claims["exp"], UTC)
    login = datetime.fromtimestamp(claims["auth"], UTC)
    half = timedelta(minutes=config.SESSION_IDLE_MIN) / 2
    return expires - now < half and expires < login + timedelta(hours=config.SESSION_MAX_HOURS)


def login_time(claims: dict) -> datetime:
    return datetime.fromtimestamp(claims["auth"], UTC)


# --- failed-login lockout ------------------------------------------------------
# In memory, per email: enough for one server process (the app runs as one,
# see services/job_queue.py). Restarting the server clears it.
_failures: dict[str, list[float]] = {}
_lock = threading.Lock()


def _window() -> float:
    return config.LOGIN_LOCKOUT_MIN * 60


def login_locked(email: str) -> bool:
    now = time.monotonic()
    with _lock:
        recent = [t for t in _failures.get(email, []) if now - t < _window()]
        _failures[email] = recent
        return len(recent) >= config.LOGIN_MAX_FAILURES


def record_failure(email: str) -> None:
    with _lock:
        _failures.setdefault(email, []).append(time.monotonic())


def clear_failures(email: str) -> None:
    with _lock:
        _failures.pop(email, None)


def reset_lockouts() -> None:
    """For tests."""
    with _lock:
        _failures.clear()
