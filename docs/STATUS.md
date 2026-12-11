# Status

The pilot is being built phase by phase from `docs/PLAN.md`.

## Built

- `backend/`: FastAPI over SQLite, built from the business data in `data/`. The read API: the queue, each
  claim in full, its policy and plan, its customer and their earlier claims, the policy wording, the
  agent's instructions and the handlers.
- `agent/`: still the skeleton, `run(claim_id, thread_id)` with one tool that calls the health route.
- `dashboard/`: still the skeleton page that shows whether the backend is up.

## Commands

- `uv run -m backend.seed`: rebuild `undercover.db` from `data/`. The backend also builds it on startup if
  it is missing. Set `UNDERCOVER_DB` to use another file.
- `npm run dev`: start the backend on port 8000 and the dashboard on port 5173.
- `npm run check`: every check.
