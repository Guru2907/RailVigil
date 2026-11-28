from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.api.routes import (
    auth,
    encroachment,
    health,
    incidents,
    map_features,
    media,
    public,
    reports,
    stats,
    videos,
)

api_router = APIRouter(prefix="/api")

# Open without a login: the health check, signing up and logging in, and the
# landing page's overview (routes/public.py says exactly what it shows).
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(public.router)

# The working app: every route needs a logged-in user.
_logged_in = [Depends(get_current_user)]
for _module in (videos, incidents, media, encroachment, reports, map_features, stats):
    api_router.include_router(_module.router, dependencies=_logged_in)
