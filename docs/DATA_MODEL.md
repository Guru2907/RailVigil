# Data model

## Tables (PostgreSQL + PostGIS, or SQLite fallback; Alembic head `c4f8a2d61e57`)
All `created_at` columns are timezone-aware (`timestamptz` on PostgreSQL) and stored as UTC.

- `videos` — one upload and its job state: `status` (`awaiting_zone` / queued / processing / done / failed), `progress`, `attempts`, `error`, `zone_json` (normalized points + source), `camera_label`, optional camera `latitude`/`longitude` (map pin; incidents of located videos appear on the GIS map), fps/size/duration, `output_video_path` (internal only; API exposes `has_output`).
- `incidents` — confirmed intrusion events per video (class, event type, severity, dwell, penetration, risk, snapshot path). Replaced as a whole when a video is re-run.
- `videos.uploaded_by` — the user who uploaded the video.
- `detections` — defined but never written.
- `users` — accounts: email (unique, lower-case), Argon2 password hash, full name, designation, railway division, active flag, session version (raised on log-out and password change), created and last-login times. See [ACCOUNTS.md](ACCOUNTS.md).

### Encroachment (`app/db/models/encroachment.py`)
Ids are full UUID hex strings. Locations are plain `latitude`/`longitude` columns (both databases); on PostgreSQL a GiST index on the point as geography (`ix_encroachment_sites_geog`) backs "within R metres" searches with PostGIS, and SQLite uses a bounding box plus haversine.

| Table | Key columns |
|---|---|
| `media` | one uploaded photo: status (queued / processing / done / failed), attempts, error, original filename, **sha256 (unique: the same file twice is one row)**, size, `captured_at` (EXIF, read as IST, stored UTC), `latitude`/`longitude` + `location_source` (exif / pin / none), zone, camera label, storage keys (original, annotated), model versions, `uploaded_by` |
| `encroachment_findings` | one potential encroachment in a photo: class, model label, confidence, box, zone hit, overlap ratio and area, severity score and band, notes, model sources, crop key, `site_id` (null for photos without a location) |
| `encroachment_sites` | a place reported again and again: class, location, status, finding count, worst severity, first/last reported |
| `site_history` | every status change of a site (from → to, note, actor name and `actor_id`); site creation and automatic reopening included (actor `system`) |
| `reports` | `report_no` (unique, `RV-ENC-YYYY-NNNNNN`), kind, reason (new_site / critical_finding / re_encroached), site, photo, finding |
| `report_counters` | last number per kind and year; incremented atomically inside the transaction that issues the report |

**Sites** (`services/site_service.py`): a finding joins the nearest site of the same class within `ENC_SITE_RADIUS_M` (25 m), else starts one. A **resolved** site found again is reopened as re-encroached; a **false_positive** site keeps its status (the finding is still attached). Workflow: `reported → under_review → verified → action_taken → resolved`, or `→ false_positive`; closed sites can be reopened to `reported`. Invalid moves are rejected with HTTP 409.

**Files** (`services/storage_service.py`): stored under `STORAGE_DIR` by key (`media/<id>/original.jpg`, `…/annotated.jpg`, `…/crops/NN.jpg`); only keys are in the database.

## Future work
- `locations`: named places or cameras with a saved railway-land polygon.
- `media` for videos too, replacing `videos` (one job model for photographs and video).
- Findings: the segmentation mask itself, track zones from detected rails, distance to the rail in metres.
- Reports: PDF file and assignee.

An `intrusion_events` table replacing `incidents` was considered and dropped; intrusion results stay in `incidents`.

**Report numbers:** `RV-ENC-YYYY-NNNNNN` (and `RV-INT-YYYY-NNNNNN` reserved for intrusion), issued from the `report_counters` row inside the same transaction (atomic `UPDATE … RETURNING`), so they are unique under concurrent jobs.

**Media files are never stored in the database**, only their storage keys and checksums (see ADR-0002).
