import uuid
from datetime import UTC, datetime

from sqlalchemy import Boolean, Column, DateTime, Integer, String

from app.db.database import Base


def _uuid():
    return uuid.uuid4().hex


class User(Base):
    """An officer account. Passwords are stored only as Argon2 hashes
    (app/core/security.py). Ids are UUID hex strings; ids made by older
    versions are 8 characters long and stay valid."""

    __tablename__ = "users"

    id = Column(String, primary_key=True, default=_uuid)
    email = Column(String, unique=True, nullable=False)     # stored lower-case
    hashed_password = Column(String, nullable=False)
    full_name = Column(String(100), nullable=False, default="")
    designation = Column(String(100), nullable=True)        # e.g. Section Engineer
    division = Column(String(100), nullable=True)           # railway zone or division
    is_active = Column(Boolean, nullable=False, default=True)
    # Part of every login token. Raised on log-out and password change, which
    # ends every session issued before (app/api/deps.py).
    token_version = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(UTC))
    last_login_at = Column(DateTime(timezone=True), nullable=True)

    @property
    def display_name(self) -> str:
        return self.full_name or self.email
