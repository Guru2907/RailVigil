"""Limits of the public demo site (services/demo_limits.py): per-IP request,
login and sign-up rates, site-wide sign-up caps, daily upload quotas and the
free-disk guard. All of them are off unless DEMO_LIMITS is on."""

import pytest
from conftest import TEST_OFFICER, write_synthetic_video
from fastapi.testclient import TestClient

# Photo upload helpers and the fake-detector fixture from the media API tests.
from test_media_api import api, photo, upload  # noqa: F401

from app.core import config
from app.db.database import SessionLocal
from app.db.models.video import Video
from app.main import app
from app.services import demo_limits, job_queue
from app.services.job_queue import JobQueue
from app.utils.file_utils import raw_dir


@pytest.fixture(autouse=True)
def limits_on(monkeypatch):
    monkeypatch.setattr(config, "DEMO_LIMITS", True)
    demo_limits.reset()
    yield
    demo_limits.reset()


@pytest.fixture
def client():
    job_queue.set_queue(JobQueue(runner=lambda *a: None, recover=lambda: [], worker_count=1))
    with TestClient(app) as c:
        yield c
    job_queue.set_queue(None)


def signup(client, n, **headers):
    body = {"full_name": "Recruiter", "email": f"r{n}@example.com", "password": "railway-land-42"}
    return client.post("/api/auth/signup", json=body, headers=headers)


# --- per-IP limits ----------------------------------------------------------------

def test_requests_per_minute_are_limited_but_health_is_not(client, monkeypatch):
    monkeypatch.setattr(config, "RATE_API_PER_MIN", 3)
    for _ in range(3):
        assert client.get("/api/public/overview").status_code == 200
    r = client.get("/api/public/overview")
    assert r.status_code == 429
    assert int(r.headers["Retry-After"]) >= 1
    assert "slow down" in r.json()["detail"]
    assert client.get("/api/health").status_code == 200


def test_limits_are_off_without_demo_limits(client, monkeypatch):
    monkeypatch.setattr(config, "DEMO_LIMITS", False)
    monkeypatch.setattr(config, "RATE_API_PER_MIN", 1)
    for _ in range(3):
        assert client.get("/api/public/overview").status_code == 200


def test_proxy_header_gives_each_visitor_their_own_counter(client, monkeypatch):
    monkeypatch.setattr(config, "CLIENT_IP_HEADER", "X-RV-Client")
    monkeypatch.setattr(config, "RATE_API_PER_MIN", 2)
    a, b = {"X-RV-Client": "203.0.113.1"}, {"X-RV-Client": "203.0.113.2"}
    for _ in range(2):
        assert client.get("/api/public/overview", headers=a).status_code == 200
    assert client.get("/api/public/overview", headers=a).status_code == 429
    assert client.get("/api/public/overview", headers=b).status_code == 200


def test_login_attempts_per_minute_are_limited(client, monkeypatch):
    monkeypatch.setattr(config, "RATE_LOGIN_PER_MIN", 2)
    body = {"email": "nobody@example.com", "password": "wrong-password-1"}
    for n in range(2):
        # different emails, so the per-account lockout does not kick in first
        assert client.post("/api/auth/login", json={**body, "email": f"n{n}@example.com"}).status_code == 401
    r = client.post("/api/auth/login", json=body)
    assert r.status_code == 429
    assert "login attempts" in r.json()["detail"]


def test_signups_per_ip_per_hour_are_limited(client, monkeypatch):
    monkeypatch.setattr(config, "SIGNUP_PER_IP_PER_HOUR", 2)
    assert signup(client, 1).status_code == 202
    assert signup(client, 2).status_code == 202
    assert signup(client, 3).status_code == 429


# --- site-wide sign-up caps -------------------------------------------------------

@pytest.mark.parametrize("setting", ["MAX_USERS", "SIGNUP_PER_HOUR", "SIGNUP_PER_DAY"])
def test_site_wide_signup_caps(client, monkeypatch, setting):
    monkeypatch.setattr(config, setting, 1)
    assert signup(client, 1).status_code == 202
    r = signup(client, 2)
    assert r.status_code == 429
    assert "paused" in r.json()["detail"]


# --- upload quotas ----------------------------------------------------------------

def test_photos_per_account_per_day(api, tmp_path, monkeypatch):  # noqa: F811
    client, queue = api
    monkeypatch.setattr(config, "USER_PHOTOS_PER_DAY", 2)
    assert upload(client, photo(tmp_path), photo(tmp_path)).status_code == 200
    queue.wait_idle(timeout=30)
    r = upload(client, photo(tmp_path))
    assert r.status_code == 429
    assert "0 left today" in r.json()["detail"]


def test_photos_per_site_per_day(api, tmp_path, monkeypatch):  # noqa: F811
    client, queue = api
    monkeypatch.setattr(config, "SITE_PHOTOS_PER_DAY", 1)
    r = upload(client, photo(tmp_path), photo(tmp_path))
    assert r.status_code == 429
    assert "today's photo limit" in r.json()["detail"]


def test_upload_refused_when_disk_is_nearly_full(api, tmp_path, monkeypatch):  # noqa: F811
    client, _ = api
    monkeypatch.setattr(config, "MIN_FREE_DISK_MB", 10**12)
    r = upload(client, photo(tmp_path))
    assert r.status_code == 507


def _add_video(uploaded_by):
    db = SessionLocal()
    try:
        db.add(Video(filename="old.mp4", original_filename="old.mp4", status="completed",
                     uploaded_by=uploaded_by))
        db.commit()
    finally:
        db.close()


def test_videos_per_account_per_day_and_nothing_is_stored(client, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "USER_VIDEOS_PER_DAY", 1)
    _add_video(TEST_OFFICER.id)
    before = set(raw_dir().glob("*")) if raw_dir().exists() else set()
    path = write_synthetic_video(tmp_path / "clip.mp4")
    with open(path, "rb") as f:
        r = client.post("/api/videos", files={"video": ("clip.mp4", f, "video/mp4")},
                        data={"zone_points": "[[10,10],[200,10],[200,150],[10,150]]"})
    assert r.status_code == 429
    assert "videos per account" in r.json()["detail"]
    after = set(raw_dir().glob("*")) if raw_dir().exists() else set()
    assert after == before


def test_videos_per_site_per_day(client, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "SITE_VIDEOS_PER_DAY", 1)
    _add_video("someone-else")
    path = write_synthetic_video(tmp_path / "clip.mp4")
    with open(path, "rb") as f:
        r = client.post("/api/videos", files={"video": ("clip.mp4", f, "video/mp4")},
                        data={"zone_points": "[[10,10],[200,10],[200,150],[10,150]]"})
    assert r.status_code == 429
    assert "today's video limit" in r.json()["detail"]
