# RailVigil backend

FastAPI service with the two computer-vision pipelines: encroachment in photographs and intrusion in video, plus accounts, sites, reports, the map and statistics. See the root [README](../README.md) for the whole project.

## Run
```bash
python -m venv .venv
.venv\Scripts\activate            # Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt   # runtime only: requirements.txt
copy .env.example .env            # then set SECRET_KEY (and DATABASE_URL for PostgreSQL)
uvicorn app.main:app --reload     # one process only: the job queues live inside it
```

API documentation: http://localhost:8000/docs. Model weights go in `models/` (see the root README).

## Check
```bash
pytest                    # SQLite
scripts\test_postgres.ps1 # PostgreSQL + PostGIS
ruff check .
```

## Command-line tools (`scripts/`)
- `run_image.py <image|folder> --zone "<points>"`: the encroachment pipeline on photographs, without the API.
- `run_clip.py <video> --zone "<points>"`: the intrusion pipeline on one clip.
- `evaluate_intrusion.py`: event-level evaluation and dwell sweeps on labelled clips.
- `build_world_model.py`: builds the YOLO-World model with RailVigil's prompts.
- `seed_sample_sites.py`: loads located dataset photographs as sample data (`--remove` deletes it).
- `setup_postgres.ps1`, `test_postgres.ps1`: local PostgreSQL setup and the test run against it.

## Notes
- Every route except `/api/health`, `/api/auth/*` and `/api/public/*` needs a logged-in user ([docs/ACCOUNTS.md](../docs/ACCOUNTS.md)).
- Zones are described in [docs/ZONES.md](../docs/ZONES.md): an upload needs a drawn zone, a `zone_sidecar` JSON field, or a `CAMERA_ZONES` entry for its camera label. A missing zone is rejected, never replaced by the whole frame.
- Schema changes come with an Alembic migration; `tests/db/test_migrations.py` fails if the models and the migrations drift apart.
