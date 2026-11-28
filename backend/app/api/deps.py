"""Request dependencies shared by the routes."""

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.core import config, security
from app.db.database import get_db
from app.db.models.user import User

LOG_IN = "Log in to continue."
ENDED = "Your session has ended. Log in again."


def token_from(request: Request) -> str | None:
    token = request.cookies.get(config.SESSION_COOKIE)
    if token:
        return token
    header = request.headers.get("Authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip() or None
    return None


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    """The logged-in user, or 401. Used on every route of the working app.
    Renews the session (app/api/session.py) when it is past half its life."""
    token = token_from(request)
    if not token:
        raise HTTPException(status_code=401, detail=LOG_IN)
    try:
        claims = security.read_token(token)
    except security.TokenExpired:
        raise HTTPException(status_code=401, detail=ENDED) from None
    except security.TokenInvalid:
        raise HTTPException(status_code=401, detail=LOG_IN) from None
    user = db.get(User, claims["sub"])
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail=LOG_IN)
    if claims["ver"] != user.token_version:      # logged out, or the password changed since
        raise HTTPException(status_code=401, detail=ENDED)
    if security.needs_renewal(claims):
        request.state.renewed_session = security.create_token(
            user.id, user.token_version, auth_time=security.login_time(claims))
    return user
