# QuickCompare

Quick-commerce price comparison (Blinkit, Zepto, Swiggy Instamart) plus a multi-vendor marketplace.

**Stack:** React (Vite) · FastAPI · SQLAlchemy · PostgreSQL / SQLite · Playwright · BeautifulSoup

> Platform prices in this repo are **sample data** (Blinkit and Zepto values are the ones from the assignment table; Instamart prices, MRPs, delivery fees and times are made up). Payments are simulated.

## Run it

Needs Python 3.11+. The frontend is already built, so Node.js is not needed just to run.

```bash
./run.sh          # macOS / Linux
run.bat           # Windows
```

Open http://localhost:8000. API docs: http://localhost:8000/docs

| Role | Email | Password |
|---|---|---|
| Admin | admin@example.com | Demo@12345 |
| Customer | customer@example.com | Demo@12345 |
| Vendor (approved) | vendor1@example.com, vendor2@example.com | Demo@12345 |
| Vendor (pending) | vendor3@example.com | Demo@12345 |

To reset the data, stop the server and delete `backend/quickcompare.db`.

### Development mode

```bash
cd backend && python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload            # API on :8000
cd ../frontend && npm ci && npm run dev  # UI on :5173
```

### PostgreSQL / Supabase

Copy `backend/.env.example` to `backend/.env` and set `DATABASE_URL`. Tables are created on startup.
Or run `docker compose up --build`.

## Tests

```bash
cd backend && pytest                       # API, orders, matching, pipeline, concurrency
cd frontend && npm test                    # components and API helpers
cd frontend && npm run build && cd .. && playwright install chromium && pytest e2e -c backend/pytest.ini --rootdir .
```

`TEST_DATABASE_URL=postgresql://…` runs the backend tests on PostgreSQL. **It drops all tables in that database.**

Data extraction demo (local practice store only):

```bash
cd backend && python -m app.pipeline.demo --browser
```

## Environment variables

See [backend/.env.example](backend/.env.example). `.env` is git-ignored.

## Deployment

One container serves both API and UI (`Dockerfile`). On a host such as Render or Railway:

1. Create a PostgreSQL database.
2. Deploy this repo with the Dockerfile.
3. Set `APP_ENV=production`, `DATABASE_URL`, `SECRET_KEY` (32+ chars), `SEED_DEMO_DATA=false`, `REFRESH_MINUTES=0` until a real data feed is configured.
4. Run `python -m app.create_admin you@example.com "Your Name"` once.

Run the price scheduler in a single instance only.

## Project layout

```
backend/app/        models, schemas, security, routers/, services/, pipeline/
backend/tests/      pytest
frontend/src/       React pages
e2e/                browser test
docs/               architecture, database, API, data extraction, explanation notes, screenshots
```

## Known limitations

- No live Blinkit/Zepto data. See [docs/DATA_EXTRACTION.md](docs/DATA_EXTRACTION.md).
- Payments and payouts are simulated; no gateway is connected.
- No database migrations (add Alembic before changing a live schema).
- No login rate limiting, email verification or password reset.
- Tokens are kept in `localStorage`; use HttpOnly cookies for a hardened deployment.
- A vendor editing stock overwrites the number, so a sale made while the form is open can be lost.
- The cart shows the price at the time of adding; the server charges the current price.
- Web only (works on phone screens). There is no native mobile app.
- The Docker files and CI workflow have not been run yet.
