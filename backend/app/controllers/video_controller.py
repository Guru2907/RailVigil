from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.db.repositories import video_repository
from app.services import video_service


def upload_video(db: Session, video: UploadFile, zone_raw: str | None,
                 camera_label: str | None, zone_sidecar: str | None = None,
                 latitude: float | None = None, longitude: float | None = None,
                 uploaded_by: str | None = None):
    return video_service.ingest_upload(db, video, zone_raw, camera_label, zone_sidecar, latitude, longitude,
                                       uploaded_by=uploaded_by)


def get_video_status(db: Session, video_id: str):
    video = video_repository.get_video(db, video_id)
    if video is None:
        raise HTTPException(status_code=404, detail="Video not found")
    return video


def get_all_videos(db: Session):
    return video_repository.list_videos(db)


def assign_zone(db: Session, video_id: str, zone_points):
    return video_service.assign_zone(db, video_id, zone_points)
