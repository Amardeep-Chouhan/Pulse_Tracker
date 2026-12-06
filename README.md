# PulseTrack

**Multi-site web analytics for developers and website owners**

[Live application](https://pulse-tracker-3nxr.onrender.com) · [Explore the demo](https://pulse-tracker-3nxr.onrender.com/#/demo) · [API docs](https://pulse-tracker-3nxr.onrender.com/docs) · [Local setup](#local-setup)

[![CI](https://github.com/Amardeep-Chouhan/Pulse_Tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/Amardeep-Chouhan/Pulse_Tracker/actions/workflows/ci.yml)

[![PulseTrack analytics dashboard](./frontend/public/pulsetrack-cover.png)](https://pulse-tracker-3nxr.onrender.com/#/demo)

Which page brings visitors in? How long do they stay active? How many reach checkout? PulseTrack connects page views and selected clicks into sessions so website owners can answer those questions across multiple verified domains.

**Try it without an account.** Open the [demo dashboard](https://pulse-tracker-3nxr.onrender.com/#/demo) for illustrative data. The hosted app may take a moment to wake up. Signed-in reports use events collected from your own sites.

## Reports

Ten analytics endpoints power the dashboard. Each path below is relative to `/api/v1/websites/{website_id}/analytics/`.

| Question | Report endpoints |
| --- | --- |
| How is traffic changing over time? | `overview`, `daily`, `comparison` |
| Which pages and actions are most popular? | `top-pages`, `events` |
| How many visitors come back? | `visitors` |
| Where do sessions start and end? | `session-report` |
| Which pages hold attention? | `engagement` |
| How many completed sessions had one page view and no other actions? | `bounce-rate` |
| How many sessions completed a sequence of steps? | `funnel` |

For example, a store owner can define a funnel from a product page to an **Add to cart** click and then a checkout page. The report counts sessions that complete the steps in order.

## Install the tracker

1. Sign in, open **Websites**, and add the exact domain visitors use.
2. Choose **one** ownership check. For file verification, publish the supplied text at `https://your-domain.example/pulsetrack-verify.txt`. In Vite or Next.js, create a file named `public/pulsetrack-verify.txt` and redeploy. Alternatively, add the supplied TXT record with your DNS provider.
3. Run the matching verification check in PulseTrack. File verification requires a direct HTTPS 200 response from a public IPv4 address.
4. Copy the generated snippet into the shared layout of the verified site. Replace the placeholder below with that site's public ID.

```html
<script defer
  src="https://pulse-tracker-3nxr.onrender.com/static/tracker.js"
  data-website-id="YOUR_WEBSITE_PUBLIC_ID"></script>
```

5. To track a specific action, label the element in your site's source code.

```html
<button data-pulsetrack-click="add_to_cart">Add to cart</button>
```

6. Deploy your site, visit a page, and click the labeled button. Select **Check installation** in PulseTrack and look for `page_view` and `click_add_to_cart` in the events report. Visitors need no console commands.

The public ID identifies the website. Never put a password, JWT secret or database URL in the snippet.

## Architecture

```mermaid
flowchart TD
    A[Tracked website] --> B[JavaScript tracker]
    B --> C[FastAPI collector]
    D[React dashboard] --> E[FastAPI account and reporting routes]
    C --> F[(PostgreSQL)]
    E --> F
    C --> G[(Redis)]
    E --> G
    G --> H[Celery export worker]
    H --> F
    H --> G
```

| Layer | Implementation |
| --- | --- |
| Dashboard | React, TypeScript, Vite |
| API | Python, FastAPI, Pydantic |
| Storage | PostgreSQL, SQLAlchemy, asyncpg, Alembic |
| Rate limits and exports | Redis, Celery |
| Development and testing | Docker Compose, pytest, GitHub Actions |
| Hosted application | Render web service, Neon PostgreSQL, Render Key Value |

- **Event integrity.** A unique constraint on website ID and event ID prevents retries from inflating counts. Later measurements can increase active time on the original page view.
- **Access control.** Protected reports check website ownership. Authentication uses short-lived JWTs, rotating refresh cookies and session revocation.
- **Collection.** The collector checks the website's verification status and request origin, limits request size and applies Redis quotas. Browser origin checks cannot guarantee that every submitted event is genuine.
- **Exports.** Celery generates Top Pages CSV files. Downloads require owner access and a signed, time-limited export ID. A running worker is required. The local Compose setup includes it. Hosted export availability depends on worker deployment.

## Local setup

Use Python 3.12, Node.js 24, Git and Docker Compose. The commands below use Windows PowerShell.

```powershell
git clone https://github.com/Amardeep-Chouhan/Pulse_Tracker.git
cd Pulse_Tracker
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python scripts/rotate_local_jwt.py
```

For a fresh clone, edit the new `.env` before starting Docker. Set a local PostgreSQL password and put its URL-encoded form in `PULSETRACK_DATABASE_URL`. Keep the PostgreSQL and Redis ports consistent with their respective URLs. Use free host ports if the defaults are occupied. Never commit `.env`.

```powershell
docker compose up -d --wait postgres redis
python -m alembic upgrade head
docker compose up -d --build worker
python -m uvicorn app.main:app --reload
```

In a second terminal, from the repository root:

```powershell
cd frontend
npm ci
npm run dev
```

Open the [dashboard](http://127.0.0.1:5173), [Swagger UI](http://127.0.0.1:8000/docs) or [database health check](http://127.0.0.1:8000/health/database). For external visitors, the tracker needs a publicly reachable HTTPS address.

## Tests and CI

Use a separate, migrated PostgreSQL database named `pulsetrack_test_*` and an isolated Redis database. In a dedicated shell, set `PULSETRACK_DATABASE_URL` and `PULSETRACK_REDIS_URL` to those test services before running the following commands. Never point tests at production.

```powershell
$env:PULSETRACK_ENVIRONMENT = "test"
python -m alembic upgrade head
python -m pytest -q
cd frontend
npm run lint
npm run build
```

The 19-test baseline covers event deduplication, report permissions, refresh-token replay, input validation, collection limits and signed exports. [GitHub Actions](./.github/workflows/ci.yml) runs migrations, backend tests, frontend lint and the production build on pushes and pull requests.

## Deployment and privacy

Build the React frontend in `frontend/` before starting FastAPI. With `PULSETRACK_ENVIRONMENT=production`, FastAPI serves the built dashboard from `frontend/dist`. Configure `PULSETRACK_DATABASE_URL`, `PULSETRACK_REDIS_URL` and a separate `PULSETRACK_JWT_SECRET` in the hosting environment. Apply migrations before serving traffic. See [the worker configuration](./compose.yaml) for the separate export process.

The tracker uses browser storage for visitor and session identifiers. A unique visitor represents a browser identifier, so one person using multiple devices can count more than once. Avoid personal data in URL paths and event labels. Explain tracking to visitors and obtain consent where required.

---

Built by [Amardeep Chouhan](https://github.com/Amardeep-Chouhan) · [Open PulseTrack](https://pulse-tracker-3nxr.onrender.com)
