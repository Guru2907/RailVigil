"""The login cookie: set, cleared, and renewed while the user is active."""

from fastapi import FastAPI, Request, Response

from app.core import config


def set_session_cookie(response: Response, token: str) -> None:
    # The cookie may outlive the token; the token's own expiry decides.
    response.set_cookie(
        config.SESSION_COOKIE, token, max_age=int(config.SESSION_MAX_HOURS * 3600),
        httponly=True, samesite="lax", secure=config.COOKIE_SECURE, path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(config.SESSION_COOKIE, path="/", httponly=True, samesite="lax",
                           secure=config.COOKIE_SECURE)


def add_session_renewal(app: FastAPI) -> None:
    """get_current_user leaves a fresh token on request.state when the current
    one is past half its life; this puts it on whatever response the route
    returned (JSON or a file)."""

    @app.middleware("http")
    async def renew_session(request: Request, call_next):
        response = await call_next(request)
        token = getattr(request.state, "renewed_session", None)
        if token:
            set_session_cookie(response, token)
        return response
