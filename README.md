# Automated Candidate Outreach & Scheduling Agent

Runnable MVP for recruiter-led candidate outreach and interview scheduling.

## Stack

- React + Vite dashboard
- FastAPI API and Python worker
- PostgreSQL persistence (SQLite is used automatically for tests/demo when `DATABASE_URL` is not set)
- Reusable `GmailProvider` and `CalendarProvider` interfaces with deterministic demo adapters

## Local setup

```powershell
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
cd frontend
npm install
cd ..
uvicorn backend.main:app --reload
```

In a second terminal:

```powershell
cd frontend
npm run dev
```

For PostgreSQL and the worker, use Docker Compose:

```powershell
docker compose up --build
```

Docker is not required for the demo API or tests. Open `http://localhost:5173`.

## Demo walkthrough

1. Load the dashboard: seeded candidate Maya Chen is shortlisted for Senior Product Designer.
2. Review and approve the personalized outreach draft.
3. Use **Simulate reply**; the reply is parsed as interested and three mutually available slots are proposed.
4. Approve the slot proposal. The demo candidate replies: `the second slot works`.
5. The demo calendar marks that exact second slot busy immediately before booking.
6. Approve fresh options, simulate the candidate selecting the new second slot, then approve the invite.
7. The audit log shows exactly one calendar event created.

## Tests

```powershell
pytest -q
```

The tests cover approval invalidation, ambiguous reply routing, time zones, calendar conflicts, and duplicate booking prevention.
