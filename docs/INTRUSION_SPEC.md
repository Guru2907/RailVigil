# Intrusion module — specification

Owner: Siddeshwar. Code: `backend/app/cv/intrusion/`. This file describes what the code does today; update it in the same pull request as any behaviour change.

## Definition
An **intrusion** is a person, vehicle, or animal that enters a configured track-side safety zone in a video and stays there long enough to be confirmed. It is a transient event. It is never reported as encroachment.

## Pipeline (per video)
1. **Zone:** resolved by `ZoneResolver` (see [ZONES.md](ZONES.md)). Missing zone → `ZoneUnavailable` (upload can park as `awaiting_zone`). Invalid zone → 422. The whole frame is never used as a fallback.
2. **Detection + tracking:** YOLOv8n (COCO weights) with ByteTrack via `Tracker`, run on every `FRAME_SAMPLE_INTERVAL`-th frame. Classes: `INTRUSION_CLASSES` (person, bicycle, vehicles, cow/dog/horse/sheep/elephant). Detector/Tracker default `class_filter=None`; the intrusion pipeline passes the set explicitly.
3. **Inside test:** an object is inside when the bottom-centre of its box (its ground-contact point) lies in the zone polygon. `penetration_ratio` = share of the box area inside the zone.
4. **Confirmation (`temporal_engine.py`):** a track becomes an event once it has been inside for `CONFIRM_DWELL_SEC` of video time. If it is unseen for up to `MISS_GRACE_SEC` the event continues; after that it closes. Unconfirmed tracks are dropped. ID switches continue one event when IoU ≥ `ID_MERGE_MIN_IOU` (default 0.3), same class group, and the prior track was not seen this frame.
5. **Scoring (`risk_engine.py`):** `score = 100 × (w_pen × max_penetration + w_dwell × min(dwell / RISK_DWELL_NORM_SEC, 1)) × class_factor`; severity bands at 70 / 40 / 20 (critical / high / medium, else low). Rule-based, not learned.
6. **Event type:** `human_intrusion` / `persistent_human_presence`, `vehicle_intrusion`, `animal_intrusion` / `persistent_animal_presence`, otherwise `other_intrusion`.
7. **Evidence:** one snapshot per event at the confirmation frame, plus an annotated H.264 video.
8. **API** (every route needs a logged-in user, see [ACCOUNTS.md](ACCOUNTS.md)):
   - `VideoOut` exposes `has_output` (bool), never `output_video_path`.
   - `PUT /api/videos/{id}/zone` moves `awaiting_zone` → `queued`.
9. **Map:** an optional camera `latitude`/`longitude` at upload (validated: both or neither). `GET /api/map/features?layers=sites,intrusions` returns confirmed incidents of located videos as `intrusion_incident` points, which the GIS map shows as a separate layer.

## Parameters

| Setting | Value | Note |
|---|---|---|
| `CONF_THRESHOLD` | 0.35 | detector confidence cut-off |
| `FRAME_SAMPLE_INTERVAL` | 3 | detection on every 3rd frame |
| `CONFIRM_DWELL_SEC` | 1.0 s | validated on 15 labelled clips, 2026-11-26 (`docs/EVALUATION.md`) |
| `MISS_GRACE_SEC` | 1.0 s | |
| `ID_MERGE_MIN_IOU` | 0.3 | continue event after tracker ID switch |
| `PERSISTENT_DWELL_THRESHOLD_SEC` | 8 s | demo value |
| Risk weights | 0.6 penetration / 0.4 dwell | class factors in `config.py` |

Only `CONFIRM_DWELL_SEC` was swept on labelled footage (15 clips, 13 intrusions: all caught at 0.3–1.0 s; from 1.5 s short intrusions are missed). The other values are candidates. Results: [EVALUATION.md](EVALUATION.md).

## Evaluation and regression
- Labels: `datasets/intrusion/labels.csv` (15 clips, start and end times checked by watching each clip)
- Script: `backend/scripts/evaluate_intrusion.py`
- Golden clips: set `GOLDEN_CLIPS_DIR`; tests in `backend/tests/regression/` marked `requires_weights` (skipped in CI)

## Known limitations
- A tracker ID switch with IoU below `ID_MERGE_MIN_IOU` (or different class group) can still split one object into two events.
- A fixed camera is assumed; the zone does not move with the camera.

## Persistence
Results are stored in `incidents` (see [DATA_MODEL.md](DATA_MODEL.md)); the video records who uploaded it. A separate `intrusion_events` table with report numbers was considered and dropped.

## Related
Deferred zone upload flow: see [ZONES.md](ZONES.md).
