"""Limits for the public demo site (config.DEMO_LIMITS).

The live portfolio copy has open sign-up, so anyone with the link can make an
account and upload. These checks keep that from flooding the server, filling
its disk or running up its bandwidth. Locally and in tests they are off.

Two kinds of limit:
  * per IP, counted in memory (one process; see services/job_queue.py):
    requests per minute, logins per minute, sign-ups per hour.
    A restart resets them, which is fine for a few minutes' window.
  * per account and for the whole site, counted in the database over the last
    24 hours: photos, videos and new accounts. These survive restarts and
    cannot be dodged by changing IP.

The reverse proxy (deploy/aws/nginx.conf) has its own, coarser limits in
front of these.
"""

import shutil
import threading
import time
from datetime import UTC, datetime, timedelta

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import config
from app.core.errors import AppError
from app.db.models.encroachment import Media
from app.db.models.user import User
from app.db.models.video import Video

# --- per-IP counters ---------------------------------------------------------

_hits: dict[tuple[str, str, int], int] = {}
_lock = threading.Lock()
_last_prune = 0.0


def reset() -> None:
    """Forget every counter (tests)."""
    with _lock:
        _hits.clear()


def _prune(now: float) -> None:
    """Drop windows that have ended, at most once a minute."""
    global _last_prune
    if now - _last_prune < 60:
        return
    _last_prune = now
    for key in [k for k in _hits if (k[2] + 1) * _window_len(k[0]) < now]:
        del _hits[key]


_WINDOWS = {"api": 60, "login": 60, "signup": 3600}


def _window_len(bucket: str) -> int:
    return _WINDOWS[bucket]


def hit(bucket: str, ip: str, limit: int) -> int | None:
    """Count one request. Returns None if it is allowed, otherwise the
    seconds until the window resets (for Retry-After)."""
    length = _window_len(bucket)
    now = time.time()
    window = int(now // length)
    with _lock:
        _prune(now)
        key = (bucket, ip, window)
        _hits[key] = _hits.get(key, 0) + 1
        if _hits[key] <= limit:
            return None
    return max(1, int((window + 1) * length - now))


def client_ip(request: Request) -> str:
    if config.CLIENT_IP_HEADER:
        value = request.headers.get(config.CLIENT_IP_HEADER, "").strip()
        if value:
            return value[:64]
    return request.client.host if request.client else "unknown"


def _too_many(message: str, retry_after: int) -> JSONResponse:
    return JSONResponse(status_code=429, content={"detail": message},
                        headers={"Retry-After": str(retry_after)})


def add_rate_limits(app: FastAPI) -> None:
    """Per-IP limits on every API request. Registered inside the CORS layer,
    so a 429 still carries CORS headers and the frontend can read it."""

    @app.middleware("http")
    async def rate_limit(request: Request, call_next):
        path = request.url.path
        if not config.DEMO_LIMITS or not path.startswith("/api") or path == "/api/health":
            return await call_next(request)
        ip = client_ip(request)
        if (wait := hit("api", ip, config.RATE_API_PER_MIN)) is not None:
            return _too_many("Too many requests. Please slow down and try again in a minute.", wait)
        if request.method == "POST" and path == "/api/auth/login":
            if (wait := hit("login", ip, config.RATE_LOGIN_PER_MIN)) is not None:
                return _too_many("Too many login attempts. Try again in a minute.", wait)
        if request.method == "POST" and path == "/api/auth/signup":
            if (wait := hit("signup", ip, config.SIGNUP_PER_IP_PER_HOUR)) is not None:
                return _too_many("Too many sign-ups from this network. Try again later.", wait)
        return await call_next(request)


# --- database-backed quotas --------------------------------------------------

def _since(hours: float) -> datetime:
    return datetime.now(UTC) - timedelta(hours=hours)


def _count(db: Session, model, *where) -> int:
    return db.scalar(select(func.count()).select_from(model).where(*where)) or 0


def check_signup(db: Session) -> None:
    """Site-wide caps on new accounts."""
    if not config.DEMO_LIMITS:
        return
    busy = AppError("Sign-up is paused for now on this demo. Please try again later.", 429)
    if _count(db, User) >= config.MAX_USERS:
        raise busy
    if _count(db, User, User.created_at >= _since(1)) >= config.SIGNUP_PER_HOUR:
        raise busy
    if _count(db, User, User.created_at >= _since(24)) >= config.SIGNUP_PER_DAY:
        raise busy


def check_disk() -> None:
    if not config.DEMO_LIMITS:
        return
    config.STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    free_mb = shutil.disk_usage(config.STORAGE_DIR).free / (1024 * 1024)
    if free_mb < config.MIN_FREE_DISK_MB:
        raise AppError("The demo server is out of upload space. Please try again later.", 507)


def check_photos(db: Session, user_id: str | None, count: int) -> None:
    """Before `count` new photos from `user_id` are stored."""
    if not config.DEMO_LIMITS:
        return
    check_disk()
    day = _since(24)
    if user_id:
        used = _count(db, Media, Media.uploaded_by == user_id, Media.created_at >= day)
        if used + count > config.USER_PHOTOS_PER_DAY:
            left = max(0, config.USER_PHOTOS_PER_DAY - used)
            raise AppError(
                f"The demo allows {config.USER_PHOTOS_PER_DAY} photos per account per day; "
                f"you have {left} left today.", 429)
    if _count(db, Media, Media.created_at >= day) + count > config.SITE_PHOTOS_PER_DAY:
        raise AppError("The demo has reached today's photo limit. Please try again tomorrow.", 429)


def check_video(db: Session, user_id: str | None) -> None:
    """Before a new video from `user_id` is stored."""
    if not config.DEMO_LIMITS:
        return
    check_disk()
    day = _since(24)
    if user_id and _count(db, Video, Video.uploaded_by == user_id,
                          Video.created_at >= day) >= config.USER_VIDEOS_PER_DAY:
        raise AppError(
            f"The demo allows {config.USER_VIDEOS_PER_DAY} videos per account per day. "
            "Please try again tomorrow.", 429)
    if _count(db, Video, Video.created_at >= day) >= config.SITE_VIDEOS_PER_DAY:
        raise AppError("The demo has reached today's video limit. Please try again tomorrow.", 429)
