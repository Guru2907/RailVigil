# Architecture

```
React 19 + Vite ──HTTP(S), session cookie──► FastAPI /api
  Accounts and public pages
   ├─ /auth/signup, /auth/login, /auth/logout, /auth/me, /auth/me/password, /auth/me/activity
   └─ /public/overview, /public/featured/photo        (no login: the landing page only)
  Intrusion (video)                                    (login required from here down)
   ├─ POST /videos ─► validate upload + zone ─► Video row (queued) ─► video job queue
   │                     cv/intrusion: YOLOv8n + ByteTrack → zone → temporal confirmation → risk
   │                     incidents + video done (one transaction)
   ├─ GET /videos, /videos/{id}, /videos/{id}/file;  PUT /videos/{id}/zone  (awaiting_zone → queued)
   └─ GET /incidents, /incidents/{id}, /incidents/{id}/snapshot
  Encroachment (photographs)
   ├─ POST /media ─► check whole batch (type, size, image, zone, EXIF GPS / pin) ─► media rows (queued)
   │                  ─► photo job queue (second JobQueue instance)
   │                     cv/encroachment: pretrained ensemble (Open Images V7 + YOLO-World)
   │                                      or fine-tuned YOLOv8-seg → railway-land rule → evidence
   │                     findings + sites (PostGIS, 25 m) + reports + photo done (one transaction)
   ├─ GET /media, /media/{id}, /media/{id}/original, /media/{id}/annotated
   ├─ GET /encroachment/findings, /encroachment/findings/{id}/crop
   ├─ GET /encroachment/sites, /encroachment/sites/{id};  PATCH /encroachment/sites/{id}  (review workflow)
   ├─ GET /reports, /reports/{report_no}
   ├─ GET /map/features   (GeoJSON: sites, and intrusion incidents of located videos)
   └─ GET /stats/summary  (both modules)
  GET /health
Storage: PostgreSQL + PostGIS (SQLite fallback) via SQLAlchemy + Alembic;
         videos under backend/data and backend/outputs; photographs and evidence under backend/storage
```

## Components
- **Job queues.** Each module has its own in-process queue with worker threads (`services/job_queue.py`). The database is the source of truth: a job left half-done by a crash is queued again on start-up, up to `MAX_JOB_ATTEMPTS`. Because the queues live in the API process, the backend runs as **one** process.
- **Shared computer vision** (`cv/common/`): detector and tracker wrappers, the model registry (every finding records `model@version`), zone geometry and the zone resolver ([ZONES.md](ZONES.md)).
- **Encroachment** (`cv/encroachment/`): detectors, class mapping, the railway-land rule and evidence; sites and reports in `services/site_service.py` and `services/report_service.py` ([ENCROACHMENT_SPEC.md](ENCROACHMENT_SPEC.md)).
- **Intrusion** (`cv/intrusion/`): temporal confirmation and risk scoring ([INTRUSION_SPEC.md](INTRUSION_SPEC.md)).
- **Accounts** (`api/routes/auth.py`, `api/deps.py`, `api/session.py`, `core/security.py`): every working-app router is mounted behind the login dependency; sessions renew through a small middleware ([ACCOUNTS.md](ACCOUNTS.md)).
- **Errors.** Errors meant for the user carry a status and a message (`core/errors.py`); anything else is logged with its traceback and answered with a generic message and a request id.
- **Frontend** (`frontend/src/`): pages for the landing page, log-in, sign-up, dashboard, GIS map, photo analysis, sites and case files, reports and report sheets, video analysis, incidents and profile. Every app page sits behind `RequireAuth`.

## Build history
| Phase | Delivered |
|---|---|
| 0 | Backend on PostgreSQL + PostGIS: setup script, timezone-aware timestamps, CI on both databases |
| 1 | Encroachment baseline on photographs: pretrained models, drawn railway land, the rule, evidence |
| 2 | Encroachment data layer and photo API: findings, sites (PostGIS), reports, map GeoJSON, statistics |
| 3 | Frontend: photo and video analysis, sites, reports, GIS map, dashboard for both modules |
| 4 | Dataset of 561 photographs, blind test key, second labeller, fine-tuned models, intrusion labels and dwell sweep ([EVALUATION.md](EVALUATION.md)) |
| 5 | Interface rebuilt; user accounts and sessions; dwell time of 1.0 s by default |

## Future work
- Railway land and track zones derived from detected rails instead of drawn by hand.
- Encroachment on video keyframes, which would also show whether a vehicle is parked or passing.
- Roles (viewer, officer, administrator) and email verification for sign-up.
- A validation key labelled from scratch, and a per-class hybrid of the pretrained and fine-tuned models chosen on it.
- PDF reports, alerts and notifications.
- Container deployment and object storage for media.

Data model: [DATA_MODEL.md](DATA_MODEL.md). Decisions: [decisions/](decisions/).
