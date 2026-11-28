"""Request and response shapes for accounts. A password never appears in a response."""

import re
from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.core import config

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _clean_email(value: str) -> str:
    value = (value or "").strip().lower()
    if len(value) > 254 or not _EMAIL.match(value):
        raise ValueError("Enter an email address such as name@example.com.")
    return value


def _clean_text(value: str | None, required: bool = False, field: str = "This field") -> str | None:
    value = (value or "").strip()
    if not value:
        if required:
            raise ValueError(f"{field} is required.")
        return None
    return value


def _check_password(value: str) -> str:
    if len(value) < config.PASSWORD_MIN_LEN:
        raise ValueError(f"Use at least {config.PASSWORD_MIN_LEN} characters.")
    if len(value) > 128:
        raise ValueError("Use at most 128 characters.")
    return value


class SignupIn(BaseModel):
    full_name: str = Field(max_length=100)
    email: str
    password: str
    designation: str | None = Field(default=None, max_length=100)
    division: str | None = Field(default=None, max_length=100)

    _email = field_validator("email")(_clean_email)
    _password = field_validator("password")(_check_password)

    @field_validator("full_name")
    @classmethod
    def _name(cls, v):
        return _clean_text(v, required=True, field="Name")

    @field_validator("designation", "division")
    @classmethod
    def _optional(cls, v):
        return _clean_text(v)


class LoginIn(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def _email(cls, v):
        return (v or "").strip().lower()


class ProfileIn(BaseModel):
    full_name: str | None = Field(default=None, max_length=100)
    designation: str | None = Field(default=None, max_length=100)
    division: str | None = Field(default=None, max_length=100)

    @field_validator("full_name")
    @classmethod
    def _name(cls, v):
        if v is None:
            return None
        return _clean_text(v, required=True, field="Name")


class PasswordChangeIn(BaseModel):
    current_password: str
    new_password: str

    _new = field_validator("new_password")(_check_password)


class SignupOut(BaseModel):
    detail: str


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    designation: str | None
    division: str | None
    created_at: datetime | None
    last_login_at: datetime | None


class ActivityItem(BaseModel):
    kind: str            # photo | video | status_change
    title: str
    detail: str | None
    link: str | None     # app path, e.g. /photos/<id>
    created_at: datetime


class ActivityOut(BaseModel):
    photos: int
    videos: int
    status_changes: int
    recent: list[ActivityItem]
