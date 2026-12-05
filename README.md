![PulseTrack — open-source website analytics](PulseTracker\frontend\public\pulsetrack-cover.png)

# PulseTrack

PulseTrack helps website owners see which pages attract visitors, where sessions end, and which actions people take next. Register a domain, verify ownership, and install a small JavaScript tracker. One dashboard can report on several websites while keeping each site's events and reports separate.

Built by **Amardeep Chouhan** and tested on a developer portfolio and **Trovato**, a deployed e-commerce application.

## Explore the dashboard

| Question | Report |
| --- | --- |
| Which pages get the most attention? | Daily views, top pages and active time |
| Who comes back? | Unique and returning visitors |
| Where do visits begin and end? | Traffic sources, entry pages, exit pages and bounce rate |
| Which actions lead to a goal? | Named clicks and ordered conversion funnels within a session |
| What changed? | Date-range filters, previous-period comparisons and Top Pages CSV exports |

The public demo at `/#/demo` uses illustrative storefront data. Signed-in reports query the selected website's collected events.

## How an event becomes a report

1. The owner proves control of a domain by publishing a verification file or a DNS TXT record.
2. The tracker sends a website ID, event ID and page path to the FastAPI collector. PulseTrack checks the website's verification status and the browser origin.
3. PostgreSQL enforces uniqueness on the website and event IDs. Retrying a page view preserves its count while a later active-time measurement can update the original event.
4. The dashboard reads owner-scoped reports. Owners can download a Top Pages CSV directly or request a background export through Redis and Celery.

| Component | Technology |
| --- | --- |
| Dashboard | React, TypeScript, Vite |
| Tracker and API | JavaScript, Python, FastAPI, Pydantic |
| Storage and migrations | PostgreSQL, async SQLAlchemy, Alembic |
| Collector limits and export jobs | Redis, Celery |
| Development and testing | Docker Compose, pytest |

## Run the public demo locally

With Node.js 24 and npm installed, run these commands from the repository root.

```sh
cd frontend
npm ci
npm run dev
```

Open [the local demo](http://127.0.0.1:5173/#/demo). The sample dashboard works independently of the backend.

## Run the full workspace

The development setup uses Python 3.14 and Docker Compose. In the repository root, configure a local `.env` for the API and Compose services. The following template matches the Windows development port mappings. Replace both placeholder secrets before starting the services. Use the same URL-safe database password in both PostgreSQL settings.

```dotenv
PULSETRACK_APP_NAME="PulseTrack API"
PULSETRACK_APP_VERSION=0.1.0
PULSETRACK_ENVIRONMENT=development
PULSETRACK_POSTGRES_DB=pulsetrack
PULSETRACK_POSTGRES_USER=pulsetrack
PULSETRACK_POSTGRES_PASSWORD=REPLACE_WITH_LOCAL_PASSWORD
PULSETRACK_POSTGRES_PORT=5433
PULSETRACK_REDIS_PORT=6380
PULSETRACK_DATABASE_URL=postgresql+asyncpg://pulsetrack:REPLACE_WITH_LOCAL_PASSWORD@localhost:5433/pulsetrack
PULSETRACK_REDIS_URL=redis://127.0.0.1:6380/0
PULSETRACK_JWT_SECRET=REPLACE_WITH_A_LONG_RANDOM_SECRET
```

In PowerShell, start the database, Redis and export worker. Install the API dependencies and apply the migrations.

```powershell
docker compose up -d --build
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m uvicorn app.main:app --reload
```

Keep the API running and start the frontend in a second terminal using the demo commands above. Open [the dashboard](http://127.0.0.1:5173) or [the local API documentation](http://127.0.0.1:8000/docs).

## Connect a website

In **Websites**, add the final domain visitors see. Choose a verification method and publish the exact challenge value shown. For a Vite site, place the file at `public/pulsetrack-verify.txt`, deploy, and open `/pulsetrack-verify.txt` on that domain before verifying.

Copy the generated tracker snippet into the site's shared layout and deploy it once. For visitors on other devices, use a publicly reachable HTTPS tracker address. Visit a page, select **Check installation**, and confirm its path appears in **Pages** for the current date range.

## Check a fresh installation

Use a separate PostgreSQL database whose name begins with `pulsetrack_test_`. Point `PULSETRACK_DATABASE_URL` in the test terminal at that database and keep Redis running. Confirm the target with `python -m alembic current --verbose`, then run:

```sh
python -m alembic upgrade head
python -m pytest -q
```

The suite exercises collector limits, duplicate events, ownership checks, report calculations and CSV export access. Frontend checks are available through `npm run lint` and `npm run build` inside `frontend/`.
