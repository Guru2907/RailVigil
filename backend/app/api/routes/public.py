"""What the public landing page may show without a login, and nothing more:
the summary numbers, the five latest report numbers, and one featured site
with the photograph of its most severe finding. Every other route needs a login.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.controllers import encroachment_controller as ctl
from app.core import config
from app.db.database import get_db
from app.db.repositories import encroachment_repository as repo
from app.services import stats_service

router = APIRouter(prefix="/public", tags=["public"])

OPEN_STATUSES = ["reported", "under_review", "verified", "action_taken"]
PUBLIC = "/api/public/featured"


def _featured_site(db: Session):
    if config.FEATURED_SITE_ID:
        site = repo.get_site(db, config.FEATURED_SITE_ID)
        if site is not None:
            return site
    sites = repo.list_sites(db, status=OPEN_STATUSES, severity=["critical", "high"], limit=1)
    return sites[0] if sites else None


def _featured_photo_id(db: Session, site) -> str | None:
    findings = repo.list_findings(db, site_id=site.id, limit=500)
    if not findings:
        return None
    return max(findings, key=lambda f: f.severity_score).media_id


@router.get("/overview")
def overview(db: Session = Depends(get_db)):
    stats = stats_service.summary(db)
    reports = [{"report_no": r.report_no, "reason": r.reason, "site_id": r.site_id, "created_at": r.created_at}
               for r in repo.list_reports(db, limit=5)]
    featured = None
    site = _featured_site(db)
    if site is not None:
        media_id = _featured_photo_id(db, site)
        media = repo.get_media(db, media_id) if media_id else None
        if media is not None:
            detail = ctl.media_detail_out(media)
            findings = [f for f in ctl.site_detail(db, site.id)["findings"] if f["media_id"] == media.id]
            featured = {
                "site": ctl.site_out(site, None),
                # Only for the configured site: the credit belongs to that photograph.
                "credit": config.FEATURED_CREDIT if site.id == config.FEATURED_SITE_ID else None,
                "photo": {
                    "id": media.id, "width": detail["width"], "height": detail["height"], "zone": detail["zone"],
                    # The id only changes the address when the featured photo changes, so a
                    # browser never shows a cached copy of the previous one. The route
                    # still serves the featured photo whatever the id says.
                    "original_url": f"{PUBLIC}/photo?v={media.id}",
                },
                # Only what the drawing needs: no notes, sources or file links.
                "findings": [{"id": f["id"], "media_id": f["media_id"], "cls": f["cls"], "label": f["label"],
                              "bbox": f["bbox"], "severity": f["severity"], "severity_score": f["severity_score"],
                              "overlap_ratio": f["overlap_ratio"]}
                             for f in findings],
            }
    return {"stats": stats, "latest_reports": reports, "featured": featured}


@router.get("/featured/photo")
def featured_photo(db: Session = Depends(get_db)):
    """The featured site's photograph. No id in the path: no other photo can be fetched here."""
    site = _featured_site(db)
    media_id = _featured_photo_id(db, site) if site is not None else None
    if media_id is None:
        raise HTTPException(status_code=404, detail="No featured photograph")
    return ctl.media_file(db, media_id, "original")
