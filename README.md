# RailVigil

**Encroachment and track-zone intrusion detection on Indian railway land, with YOLOv8, PostGIS and a review workflow for railway officers.**

[![CI](https://github.com/Guru2907/RailVigil/actions/workflows/ci.yml/badge.svg)](https://github.com/Guru2907/RailVigil/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-0.143-009688)
![React 19](https://img.shields.io/badge/React-19-61DAFB)
![PostgreSQL + PostGIS](https://img.shields.io/badge/PostgreSQL-PostGIS-336791)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**Live demo: [railvigil.vercel.app](https://railvigil.vercel.app)**. Sign up with any email to open the dashboard and analyse your own photos and videos. Uploads have daily limits on the demo; see [docs/DEPLOY.md](docs/DEPLOY.md#limits-on-the-live-site).

Railway land in India is lost slowly to shacks, dumped material and overgrowth, while people, vehicles and animals enter the track itself for a few seconds at a time. The first problem needs a register of places an officer can work through; the second needs a quick alert with a saved frame. RailVigil handles both, in two separate modules that share one platform.

Every result is a **potential** encroachment or intrusion for an officer to review. Deciding that something is illegal needs land records, and that decision stays with the officer.

---

## Contents
- [Features](#features)
- [Measured results](#measured-results)
- [Architecture](#architecture)
- [Tech stack](#tech-stack)
- [Getting started](#getting-started)
- [Configuration](#configuration)
- [Deployment](#deployment)
- [Testing](#testing)
- [Project structure](#project-structure)
- [Documentation](#documentation)
- [Team](#team)
- [License](#license)

## Features

### Encroachment (photographs)
- Upload track-side photographs with the railway land outlined on them and an optional map pin (EXIF GPS is used when present).
- Detection with a pretrained ensemble (YOLOv8s Open Images V7 + YOLOv8s-World with railway prompts), or a fine-tuned YOLOv8-seg model trained on the project's own dataset.
- Each detection is checked against the railway-land polygon and scored by class and overlap; low-confidence findings carry a "verify" note.
- Findings of one class within 25 m become a **site** (PostGIS), with numbered reports (`RV-ENC-YYYY-NNNNNN`) and a review workflow: reported → under review → verified → action taken → resolved, or false positive. A resolved site found again reopens as re-encroached.
- Evidence for every finding: the annotated photograph, a crop, the model name and version.

### Intrusion (video)
- Upload CCTV-style video with a drawn track zone (or a sidecar file or a per-camera zone) and an optional camera location.
- YOLOv8n + ByteTrack follow people, vehicles and animals; an object becomes an incident once it has stayed inside the zone for the dwell time (1.0 s by default).
- Each incident gets a rule-based risk score from depth, dwell and class, a snapshot at the moment of confirmation, and an annotated clip.

### Application
- **Dashboard** for both modules, **GIS map** of India (railway overlay, severity clusters, heatmap, intrusion layer), **sites register** with a site plan, **case file** per site, **reports register** with printable report sheets, **incidents register**.
- **Accounts:** sign-up, log-in, profile page with the user's own uploads and site reviews. Every page and API route of the working app needs a login; the landing page stays public.
- **Sessions** end after 30 minutes without activity and renew while the user works (up to 8 hours). Logging out or changing the password ends every session at once. Passwords are stored as Argon2 hashes.
- Uploads and site status changes record who made them.

## Measured results

From [docs/EVALUATION.md](docs/EVALUATION.md); every figure there comes from a script in this repository and can be reproduced.

| What was measured | Result |
|---|---|
| Dataset | 561 openly licensed photographs (India and 13 other countries), split by location; blind test key of 66 photographs labelled from scratch |
| Effect of the answer key | Same 39 photographs, same two models: a test key made by correcting the pretrained models' own detections put them 0.415 ahead; a blind key put them 0.054 ahead |
| Blind test, box AP50 (mean of four classes) | Fine-tuned YOLOv8m **0.166** against the pretrained ensemble **0.167** |
| Temporary structures (tin and tarpaulin shacks) | Fine-tuned YOLOv8m **0.160** against **0.001** for the pretrained ensemble |
| Agreement between two human labellers | 48 % of boxes, which bounds every score |
| Intrusion, 15 clips with 13 labelled intrusions | All 13 caught; at a 1.0 s dwell, 12 repeat alerts (17 at 0.6 s) and 1.75 s mean time to alert |

The application runs the pretrained ensemble by default, since no fine-tuned model beats it overall; the fine-tuned model can be switched on with `ENC_MODELS=railvigil-seg`.

## Architecture

```
React 19 + Vite  ──HTTPS (session cookie)──►  FastAPI  /api
                                               ├─ /auth/*          sign-up, log-in, profile, sessions
                                               ├─ /public/*        landing-page figures and one featured site
                                               ├─ /media, /encroachment/*, /reports      ─► photo job queue
                                               │     pretrained ensemble or fine-tuned YOLOv8-seg
                                               │     → railway-land rule → findings → sites (PostGIS, 25 m) → reports
                                               ├─ /videos, /incidents                    ─► video job queue
                                               │     YOLOv8n + ByteTrack → zone → dwell confirmation → risk → incidents
                                               └─ /map/features, /stats/summary, /health
Storage: PostgreSQL + PostGIS (SQLite fallback for development), Alembic migrations;
         photographs, evidence, videos and snapshots on disk, referenced by key
```

Both job queues run inside the API process and recover unfinished jobs on restart. Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Tech stack

| Layer | Tools |
|---|---|
| Computer vision | Ultralytics YOLOv8 (detection and segmentation), YOLO-World, ByteTrack, OpenCV, MobileSAM (pre-labelling) |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic 2, PyJWT, pwdlib (Argon2) |
| Database | PostgreSQL with PostGIS; SQLite for development |
| Frontend | React 19, Vite, Tailwind CSS 4, React Router 7, Leaflet, Recharts, lucide icons |
| Quality | pytest (SQLite and PostgreSQL), ruff, ESLint, GitHub Actions |

## Getting started

### Prerequisites
- Python 3.12, Node.js 20 or newer
- PostgreSQL 17 with PostGIS 3 (optional for development; without it the backend uses a local SQLite file)
- A GPU is optional; everything also runs on the CPU, more slowly

### Backend
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate             # Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
copy .env.example .env             # Linux/macOS: cp .env.example .env, then fill in SECRET_KEY
uvicorn app.main:app --reload      # http://localhost:8000, API docs at /docs
```

Run **one** process only: the job queues live inside it. Migrations run automatically on start-up.

PostgreSQL + PostGIS: follow [docs/SETUP_POSTGRES.md](docs/SETUP_POSTGRES.md); `scripts\setup_postgres.ps1` writes `DATABASE_URL` into `backend/.env`.

### Model weights
Weights are not stored in the repository. Put them in `backend/models/`:

| File | Used by | Where it comes from |
|---|---|---|
| `yolov8n.pt` | intrusion | Ultralytics release asset |
| `yolov8s-oiv7.pt` | encroachment (default ensemble) | Ultralytics release asset |
| `yolov8s-world-railvigil.pt` | encroachment (default ensemble) | built from `yolov8s-worldv2.pt` with `python scripts/build_world_model.py` |
| `railvigil-seg.pt` | encroachment (optional fine-tuned model) | trained with `training/train.py`, copied in with `training/promote.py` |

### Frontend
```bash
cd frontend
npm ci
copy .env.example .env.local       # sets VITE_API_BASE_URL
npm run dev                        # http://localhost:5173
```

Open the app, choose **Sign up**, then **Log in**.

## Configuration

All settings are environment variables, read from `backend/.env` ([backend/.env.example](backend/.env.example) lists them with comments). The ones that matter most:

| Variable | Purpose | Default |
|---|---|---|
| `DATABASE_URL` | PostgreSQL URL; unset means SQLite | `sqlite:///backend/railvigil.db` |
| `SECRET_KEY` | signs login tokens; **required in production** | random per start (logins end on restart) |
| `CORS_ORIGINS` | allowed frontend origins, comma-separated | `http://localhost:5173,http://127.0.0.1:5173` |
| `COOKIE_SECURE` | send the session cookie over HTTPS only | `false` |
| `SESSION_IDLE_MIN`, `SESSION_MAX_HOURS` | idle timeout and hard limit of a session | `30`, `8` |
| `ENC_MODELS` | encroachment models: the ensemble or `railvigil-seg` | `oiv7-v8s,world-v8s-railvigil` |
| `CONFIRM_DWELL_SEC` | intrusion dwell before an alert | `1.0` |
| `FEATURED_SITE_ID`, `FEATURED_CREDIT` | site and photo credit shown on the public landing page | worst open site, no credit |
| `STORAGE_DIR`, `DATA_DIR`, `OUTPUTS_DIR`, `MODELS_DIR` | where photographs, videos, outputs and weights live | folders under `backend/` |

Frontend: `VITE_API_BASE_URL`, the API address, is read at **build** time.

## Deployment

The live copy runs on Vercel (frontend) and one AWS EC2 server (API, models and PostgreSQL + PostGIS), with a nightly database copy in Neon, all on free plans. [docs/DEPLOY.md](docs/DEPLOY.md) has the steps; the server files are in [deploy/aws/](deploy/aws/).

- **One backend process** (`uvicorn app.main:app`, no `--workers`), behind nginx, which terminates HTTPS and rate-limits.
- **Same site for both halves.** The session cookie is `SameSite=Lax`. Vercel forwards `/api/*` to the server ([frontend/vercel.json](frontend/vercel.json)), so the browser only sees one site.
- **Limits for open sign-up.** `DEMO_LIMITS=true` turns on per-visitor request, login and sign-up rates, daily upload quotas per account and for the site, and a free-disk guard ([backend/app/services/demo_limits.py](backend/app/services/demo_limits.py)). They are off locally.
- Set `SECRET_KEY`, `COOKIE_SECURE=true`, `CORS_ORIGINS` and `DATABASE_URL` on the server, and keep `STORAGE_DIR`, `DATA_DIR`, `OUTPUTS_DIR` and `MODELS_DIR` on its disk.

## Testing

```bash
cd backend
pytest                              # SQLite; tests needing weights or clips are skipped without them
scripts\test_postgres.ps1           # the same suite on PostgreSQL + PostGIS
ruff check .

cd ../frontend
npm run lint
npm run build
```

Continuous integration runs the backend suite on SQLite and on PostgreSQL + PostGIS, ruff, ESLint and the production build on every pull request.

## Project structure

```
backend/
  app/api/          routes, login dependency, session cookie
  app/cv/common/    detector, tracker, zone resolver, geometry (shared)
  app/cv/encroachment/  photo pipeline: detectors, taxonomy, rule, evidence
  app/cv/intrusion/     video pipeline: temporal confirmation, risk
  app/db/           models, repositories, schemas
  app/services/     uploads, job queues, sites, reports, statistics, storage
  alembic/          migrations
  scripts/          CLI tools: run an image or a clip, evaluate intrusion, PostgreSQL setup
  tests/            pytest suite
frontend/src/       React app: pages, layouts, components, API client, auth
training/           dataset collection, pre-labelling, splits, training, evaluation
datasets/           manifest of every photograph (images and labels are not committed)
docs/               specifications, data model, evaluation, decision records
```

## Documentation

| Document | Contents |
|---|---|
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | components, API routes, request flow, future work |
| [ACCOUNTS.md](docs/ACCOUNTS.md) | sign-up, log-in, sessions and what is public |
| [ENCROACHMENT_SPEC.md](docs/ENCROACHMENT_SPEC.md) | classes, railway-land rule, sites, reports |
| [INTRUSION_SPEC.md](docs/INTRUSION_SPEC.md) | tracking, confirmation, risk score, parameters |
| [ZONES.md](docs/ZONES.md) | how zones are given, stored and validated |
| [DATA_MODEL.md](docs/DATA_MODEL.md) | tables and their relations |
| [DATASET.md](docs/DATASET.md) | sources, licences, splits, labelling |
| [EVALUATION.md](docs/EVALUATION.md) | every measured result and how to reproduce it |
| [SETUP_POSTGRES.md](docs/SETUP_POSTGRES.md) | local PostgreSQL + PostGIS |
| [training/README.md](training/README.md) | dataset and training tools, step by step |
| [decisions/](docs/decisions/) | architecture decision records |
| [submission/](docs/submission/) | final viva slides, project report and IEEE paper |

## Team

Final-year project, B.Tech Computer Science and Engineering (Networks), Presidency School of Computer Science and Engineering, Presidency University, Bengaluru, 2026–27. Guide: Dr. Impa B H, Assistant Professor, CSE.

**[Gurpreet Singh](https://github.com/Guru2907), team lead.** Designed the system and wrote most of the code (about 90 % of the commits on `main`):
- the encroachment module: photo pipeline with the YOLOv8 ensemble, zone rule and severity, PostGIS site grouping, numbered reports and their review workflow;
- the platform: FastAPI backend, accounts and sessions, the photo job queue, the React frontend, GIS map and dashboard;
- the dataset, model training and evaluation: 561 openly licensed photographs, labelling tools, fine-tuning runs and the 66-photo blind test;
- deployment: Vercel, an AWS EC2 server with PostgreSQL + PostGIS, nightly backups and the limits for the public demo.

| Member | Area |
|---|---|
| [Siddeshwar](https://github.com/siddxwar04) | Intrusion module: video job queue, tracking, dwell and risk scoring, evaluation clips and zones |
| Anam Areeba | Labelling and the second-labeller agreement study |


### Acknowledgements
Photographs from contributors to Wikimedia Commons, Mapillary, Flickr, Pixabay and the TACO dataset, used under their open licences; [`datasets/manifest.csv`](datasets/manifest.csv) records the author, source and licence of each one. Map data © OpenStreetMap contributors, railway layer © OpenRailwayMap, basemap © Esri.

## License

The code is released under the [MIT License](LICENSE). Photographs in the dataset keep their own licences, recorded per file in [`datasets/manifest.csv`](datasets/manifest.csv); the Ultralytics YOLOv8 library and its weights, which RailVigil depends on, are licensed under AGPL-3.0, so a deployment of the whole application also follows those terms (this repository's source is public).
