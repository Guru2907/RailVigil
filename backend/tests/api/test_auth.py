"""Accounts with real logins: sign up, log in, log out, profile, password,
lockout, protected routes, the public landing overview, and who is recorded
as having uploaded or changed something."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

# Photo upload helpers and the fake-detector fixture from the media API tests.
from test_media_api import api, at, photo, processed, upload  # noqa: F401

from app.core import config, security
from app.main import app

pytestmark = pytest.mark.real_auth

PASSWORD = "railway-land-42"


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def signup(client, email="asha@example.com", password=PASSWORD, **extra):
    body = {"full_name": "Asha Rao", "email": email, "password": password, **extra}
    return client.post("/api/auth/signup", json=body)


def login(client, email="asha@example.com", password=PASSWORD):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def register(client, **kw):
    """Sign up, then log in (sign-up itself never logs anyone in)."""
    assert signup(client, **kw).status_code == 202
    r = login(client, email=kw.get("email", "asha@example.com"))
    assert r.status_code == 200, r.text
    return r


# --- sign up and log in ----------------------------------------------------------

def test_signup_then_login(client):
    r = signup(client, email="  Asha@Example.COM ", designation="Section Engineer", division="Bengaluru")
    assert r.status_code == 202, r.text
    assert "set-cookie" not in r.headers                    # sign-up does not log in
    assert client.get("/api/auth/me").status_code == 401

    r = login(client, email="asha@example.com")
    assert r.status_code == 200
    user = r.json()
    assert user["email"] == "asha@example.com"            # trimmed and lower-cased
    assert (user["designation"], user["division"]) == ("Section Engineer", "Bengaluru")
    assert "password" not in str(user).lower()
    cookie = r.headers["set-cookie"].lower()
    assert config.SESSION_COOKIE in cookie and "httponly" in cookie and "samesite=lax" in cookie
    assert client.get("/api/auth/me").json()["email"] == "asha@example.com"


@pytest.mark.parametrize("body, field", [
    ({"full_name": "A", "email": "not-an-email", "password": PASSWORD}, "email"),
    ({"full_name": "A", "email": "a@example.com", "password": "short"}, "password"),
    ({"full_name": "   ", "email": "a@example.com", "password": PASSWORD}, "full_name"),
])
def test_signup_rejects_bad_input(client, body, field):
    r = client.post("/api/auth/signup", json=body)
    assert r.status_code == 422
    assert field in str(r.json())


def test_signup_does_not_reveal_a_registered_email(client):
    first = signup(client)
    again = signup(client, email="ASHA@example.com", password="a-different-pass")
    assert (first.status_code, first.json()) == (again.status_code, again.json())
    # the existing account is untouched: its own password still works, the new one does not
    assert login(client, password="a-different-pass").status_code == 401
    assert login(client).status_code == 200


def test_login_logout_and_generic_error(client):
    register(client)
    client.post("/api/auth/logout")
    assert client.get("/api/auth/me").status_code == 401

    wrong = login(client, password="wrong-password")
    unknown = login(client, email="nobody@example.com")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["detail"] == unknown.json()["detail"]    # does not reveal which emails exist

    r = login(client, email="Asha@example.com")
    assert r.status_code == 200 and r.json()["last_login_at"]
    assert client.get("/api/auth/me").status_code == 200


def test_repeated_failures_lock_the_email(client):
    signup(client)
    for _ in range(config.LOGIN_MAX_FAILURES):
        assert login(client, password="nope-nope").status_code == 401
    r = login(client)
    assert r.status_code == 429 and "Too many" in r.json()["detail"]


def test_bearer_header_works_and_a_bad_token_does_not(client):
    register(client)
    token = client.cookies.get(config.SESSION_COOKIE)
    client.cookies.clear()
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-token"}).status_code == 401


# --- sessions ---------------------------------------------------------------------

def _user_id(client):
    return client.get("/api/auth/me").json()["id"]


def _bearer(client, token):
    client.cookies.clear()
    return client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})


def test_logout_ends_every_copy_of_the_token(client):
    register(client)
    stolen = client.cookies.get(config.SESSION_COOKIE)
    assert client.post("/api/auth/logout").status_code == 204
    r = _bearer(client, stolen)
    assert r.status_code == 401 and "session has ended" in r.json()["detail"]


def test_session_ends_after_idle_time(client):
    register(client)
    uid = _user_id(client)
    long_ago = datetime.now(UTC) - timedelta(minutes=config.SESSION_IDLE_MIN + 1)
    r = _bearer(client, security.create_token(uid, 0, now=long_ago))
    assert r.status_code == 401 and "session has ended" in r.json()["detail"]


def test_active_session_is_renewed_but_not_past_the_maximum(client):
    register(client)
    uid = _user_id(client)
    # past half its life: the response carries a fresh token
    recent = datetime.now(UTC) - timedelta(minutes=config.SESSION_IDLE_MIN * 0.6)
    r = _bearer(client, security.create_token(uid, 0, now=recent))
    assert r.status_code == 200 and config.SESSION_COOKIE in r.headers.get("set-cookie", "")
    # still fresh: no new token
    r = _bearer(client, security.create_token(uid, 0))
    assert r.status_code == 200 and "set-cookie" not in r.headers
    # logged in almost SESSION_MAX_HOURS ago: the token runs out at the maximum and is not renewed
    login_at = datetime.now(UTC) - timedelta(hours=config.SESSION_MAX_HOURS) + timedelta(minutes=5)
    capped = security.create_token(uid, 0, auth_time=login_at)
    assert security.read_token(capped)["exp"] <= int((login_at + timedelta(hours=config.SESSION_MAX_HOURS)).timestamp())
    r = _bearer(client, capped)
    assert r.status_code == 200 and "set-cookie" not in r.headers


# --- protected routes -------------------------------------------------------------

@pytest.mark.parametrize("path", ["/api/media", "/api/videos", "/api/incidents", "/api/encroachment/sites",
                                  "/api/reports", "/api/map/features", "/api/stats/summary"])
def test_working_app_needs_a_login(client, path):
    r = client.get(path)
    assert r.status_code == 401 and r.json()["detail"] == "Log in to continue."


def test_open_routes(client):
    assert client.get("/api/health").status_code == 200
    r = client.get("/api/public/overview")
    assert r.status_code == 200
    assert set(r.json()) == {"stats", "latest_reports", "featured"}


# --- profile and password ------------------------------------------------------------

def test_profile_update(client):
    register(client)
    r = client.patch("/api/auth/me", json={"full_name": " Asha R ", "designation": "", "division": "SWR"})
    assert r.status_code == 200
    me = r.json()
    assert (me["full_name"], me["designation"], me["division"]) == ("Asha R", None, "SWR")
    assert client.patch("/api/auth/me", json={"full_name": "  "}).status_code == 422


def test_change_password_ends_other_sessions(client):
    register(client)
    other_device = client.cookies.get(config.SESSION_COOKIE)
    bad = client.post("/api/auth/me/password", json={"current_password": "wrong-one", "new_password": "a-new-pass-1"})
    assert bad.status_code == 400
    same = client.post("/api/auth/me/password", json={"current_password": PASSWORD, "new_password": PASSWORD})
    assert same.status_code == 400
    ok = client.post("/api/auth/me/password", json={"current_password": PASSWORD, "new_password": "a-new-pass-1"})
    assert ok.status_code == 204
    assert client.get("/api/auth/me").status_code == 200          # this session goes on with a new token
    current = client.cookies.get(config.SESSION_COOKIE)
    assert _bearer(client, other_device).status_code == 401        # older tokens stop working
    client.cookies.set(config.SESSION_COOKIE, current)
    client.post("/api/auth/logout")
    assert (login(client).status_code, login(client, password="a-new-pass-1").status_code) == (401, 200)


# --- attribution and the public overview -------------------------------------------

def test_uploads_and_status_changes_are_recorded_under_the_user(api, tmp_path):  # noqa: F811
    client, queue = api
    register(client)
    (media,) = processed(client, queue, upload(client, photo(tmp_path), **at(0)))
    site_id = media["findings"][0]["site_id"]
    r = client.patch(f"/api/encroachment/sites/{site_id}", json={"status": "under_review", "actor": "someone else"})
    assert r.status_code == 200
    assert r.json()["history"][-1]["actor"] == "Asha Rao"

    activity = client.get("/api/auth/me/activity").json()
    assert (activity["photos"], activity["videos"], activity["status_changes"]) == (1, 0, 1)
    assert [i["kind"] for i in activity["recent"]] == ["status_change", "photo"]
    assert activity["recent"][1]["link"] == f"/photos/{media['id']}"


def test_public_overview_shows_only_the_featured_site(api, tmp_path):  # noqa: F811
    client, queue = api
    register(client)
    (first,) = processed(client, queue, upload(client, photo(tmp_path), **at(0)))
    processed(client, queue, upload(client, photo(tmp_path), **at(500)))
    client.post("/api/auth/logout")

    overview = client.get("/api/public/overview").json()
    featured = overview["featured"]
    assert featured is not None and featured["findings"]
    assert set(featured["findings"][0]) == {"id", "media_id", "cls", "label", "bbox", "severity", "severity_score",
                                            "overlap_ratio"}
    assert len(overview["latest_reports"]) >= 1
    photo_resp = client.get(featured["photo"]["original_url"])
    assert photo_resp.status_code == 200 and photo_resp.content[:2] == b"\xff\xd8"
    # the address names the photo, so a new featured photo is never served from a browser's cache
    assert featured["photo"]["original_url"].endswith(f"?v={featured['photo']['id']}")
    # the id in the address cannot fetch any other photo: the route serves the featured one regardless
    other = client.get(f"/api/public/featured/photo?v={first['id']}")
    assert other.status_code == 200 and other.content == photo_resp.content

    # everything else still needs a login
    assert client.get(first["original_url"]).status_code == 401
    assert client.get(f"/api/encroachment/sites/{featured['site']['id']}").status_code == 401


def test_featured_credit_only_for_the_configured_site(api, tmp_path, monkeypatch):  # noqa: F811
    client, queue = api
    register(client)
    processed(client, queue, upload(client, photo(tmp_path), **at(0)))
    site_id = client.get("/api/encroachment/sites").json()[0]["id"]
    monkeypatch.setattr(config, "FEATURED_CREDIT", "Photograph: A. Person, Wikimedia Commons, CC BY 4.0")
    monkeypatch.setattr(config, "FEATURED_SITE_ID", site_id)
    assert client.get("/api/public/overview").json()["featured"]["credit"].startswith("Photograph: A. Person")
    monkeypatch.setattr(config, "FEATURED_SITE_ID", None)        # fallback site: no credit claimed for it
    assert client.get("/api/public/overview").json()["featured"]["credit"] is None


def test_public_overview_with_no_sites(client):
    r = client.get("/api/public/overview").json()
    assert r["featured"] is None and r["latest_reports"] == []
    assert client.get("/api/public/featured/photo").status_code == 404
