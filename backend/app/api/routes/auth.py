"""Accounts: sign up, log in, log out, and the logged-in user's profile."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, token_from
from app.api.session import clear_session_cookie, set_session_cookie
from app.core import config, security
from app.db.database import get_db
from app.db.models.encroachment import Media, SiteHistory
from app.db.models.user import User
from app.db.models.video import Video
from app.db.schemas.auth import (
    ActivityItem,
    ActivityOut,
    LoginIn,
    PasswordChangeIn,
    ProfileIn,
    SignupIn,
    SignupOut,
    UserOut,
)
from app.services import demo_limits

router = APIRouter(prefix="/auth", tags=["auth"])

WRONG_LOGIN = "Email or password is incorrect."
# The same answer whether or not the email already has an account, so sign-up
# cannot be used to find out who is registered.
SIGNUP_DONE = "If this email can be used, your account is ready. Log in with your email and password."


def user_out(u: User) -> dict:
    return {"id": u.id, "email": u.email, "full_name": u.display_name, "designation": u.designation,
            "division": u.division, "created_at": u.created_at, "last_login_at": u.last_login_at}


def _start_session(response: Response, user: User) -> None:
    set_session_cookie(response, security.create_token(user.id, user.token_version))


@router.post("/signup", response_model=SignupOut, status_code=202)
def signup(body: SignupIn, db: Session = Depends(get_db)):
    """Creates the account if the email is free. The reply, its status and the
    work done (one password hash) are the same either way, and nobody is logged
    in: the person logs in next, so an attacker learns nothing from sign-up."""
    demo_limits.check_signup(db)
    hashed = security.hash_password(body.password)
    if db.scalar(select(User).where(User.email == body.email)) is None:
        db.add(User(email=body.email, hashed_password=hashed, full_name=body.full_name,
                    designation=body.designation, division=body.division))
        try:
            db.commit()
        except IntegrityError:   # the same email signed up at the same moment
            db.rollback()
    return {"detail": SIGNUP_DONE}


@router.post("/login", response_model=UserOut)
def login(body: LoginIn, response: Response, db: Session = Depends(get_db)):
    if security.login_locked(body.email):
        raise HTTPException(status_code=429, detail=(
            f"Too many failed attempts. Try again in {int(config.LOGIN_LOCKOUT_MIN)} minutes."))
    user = db.scalar(select(User).where(User.email == body.email))
    if not security.verify_password(body.password, user.hashed_password if user else None) or not user.is_active:
        security.record_failure(body.email)
        raise HTTPException(status_code=401, detail=WRONG_LOGIN)
    security.clear_failures(body.email)
    user.last_login_at = datetime.now(UTC)
    db.commit()
    db.refresh(user)
    _start_session(response, user)
    return user_out(user)


@router.post("/logout", status_code=204)
def logout(request: Request, db: Session = Depends(get_db)):
    """Ends the session on every device: the account's session version goes up,
    so any copy of the token (a stolen one too) stops working at once."""
    token = token_from(request)
    if token:
        try:
            claims = security.read_token(token)
        except (security.TokenExpired, security.TokenInvalid):
            claims = None
        user = db.get(User, claims["sub"]) if claims else None
        if user is not None and claims["ver"] == user.token_version:
            user.token_version += 1
            db.commit()
    response = Response(status_code=204)
    clear_session_cookie(response)
    return response


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user_out(user)


@router.patch("/me", response_model=UserOut)
def update_me(body: ProfileIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    fields = body.model_dump(exclude_unset=True)
    if "full_name" in fields and fields["full_name"]:
        user.full_name = fields["full_name"]
    for name in ("designation", "division"):
        if name in fields:
            setattr(user, name, (fields[name] or "").strip() or None)
    db.commit()
    db.refresh(user)
    return user_out(user)


@router.post("/me/password", status_code=204)
def change_password(body: PasswordChangeIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not security.verify_password(body.current_password, user.hashed_password):
        raise HTTPException(status_code=400, detail="Your current password is incorrect.")
    if body.current_password == body.new_password:
        raise HTTPException(status_code=400, detail="Choose a password different from the current one.")
    user.hashed_password = security.hash_password(body.new_password)
    user.token_version += 1          # every other session ends
    db.commit()
    response = Response(status_code=204)
    _start_session(response, user)   # this one continues with a new token
    return response


@router.get("/me/activity", response_model=ActivityOut)
def my_activity(limit: int = 10, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """What this user has uploaded and changed, newest first."""
    limit = max(1, min(limit, 50))
    photos = db.scalar(select(func.count()).select_from(Media).where(Media.uploaded_by == user.id)) or 0
    videos = db.scalar(select(func.count()).select_from(Video).where(Video.uploaded_by == user.id)) or 0
    changes = db.scalar(select(func.count()).select_from(SiteHistory).where(SiteHistory.actor_id == user.id)) or 0

    items: list[ActivityItem] = []
    newest_photos = select(Media).where(Media.uploaded_by == user.id).order_by(Media.created_at.desc()).limit(limit)
    for m in db.scalars(newest_photos):
        items.append(ActivityItem(kind="photo", title=f"Uploaded photo {m.original_filename or m.id[:8]}",
                                  detail=m.status, link=f"/photos/{m.id}", created_at=m.created_at))
    newest_videos = select(Video).where(Video.uploaded_by == user.id).order_by(Video.created_at.desc()).limit(limit)
    for v in db.scalars(newest_videos):
        items.append(ActivityItem(kind="video", title=f"Uploaded video {v.original_filename or v.id}",
                                  detail=v.status, link="/upload", created_at=v.created_at))
    for h in db.scalars(select(SiteHistory).where(SiteHistory.actor_id == user.id)
                        .order_by(SiteHistory.created_at.desc()).limit(limit)):
        items.append(ActivityItem(kind="status_change",
                                  title=f"Moved a site from {h.from_status or 'new'} to {h.to_status}",
                                  detail=h.note, link=f"/sites/{h.site_id}", created_at=h.created_at))

    def _key(item):
        t = item.created_at
        return t if t.tzinfo else t.replace(tzinfo=UTC)

    items.sort(key=_key, reverse=True)
    return ActivityOut(photos=photos, videos=videos, status_changes=changes, recent=items[:limit])
