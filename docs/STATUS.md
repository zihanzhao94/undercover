# Status

The pilot from `docs/PLAN.md` is built: the backend, the UnderCover Agent and the dashboard.

## Built

- `backend/`: FastAPI over SQLite, built from the named files in `data/` (never `data/evals/`).
  - Reads: the queue in order, a claim in full, its policy and plan, its customer and their earlier
    claims, the policy wording, the agent's instructions (`backend/instructions.md`), the handlers, and a
    claim's steps.
  - The rules, in `backend/claims.py`: start, decide, sign off and pay. A claim is `waiting`,
    `in_progress`, `waiting_for_signoff` or `decided`. An approval over $1,000 waits for a handler's
    sign-off, and the backend refuses to pay it until then, whoever asks. A decision names a section of the
    wording, which the backend checks and returns with its text.
  - Every operation has an `operation_id`, a one-line docstring and no optional inputs; a test checks it.
- `agent/`: the UnderCover Agent, `create_agent` on OpenRouter (`openai/gpt-6-luna` with low reasoning
  effort, or `MODEL_NAME`). Six tools over the backend's API: read the claim, the policy, the customer and
  the wording, decide, and pay. `run(claim_id, thread_id)` takes the claim, reads its instructions from
  the backend, and adds each tool call, result and remark to the claim's trail as it goes.
- `dashboard/`: React and Vite in the UnderCover brand, light and dark.
  - The queue, with a chip for where each claim stands and a count of each state, refreshed every 3
    seconds.
  - A claim in full: the story, items, documents, policy and plan limits, the customer's earlier claims,
    and the decision with its payout, reason and the text of its policy section.
  - The agent's steps, refreshed every 1.5 seconds while the claim is waiting or in progress.
  - Sign off (choosing a handler) on a claim waiting for sign-off, and Pay on an approved, unpaid claim.
    Everything else is read only.
  - The agent's instructions, read only, as the backend serves them.
- `e2e/`: Playwright over the real backend and dashboard, on their own database (`e2e/e2e.db`, rebuilt
  every run) and ports (8011 and 5181), so they never touch the development database.

## Commands

- `uv run -m backend.seed`: rebuild `undercover.db` from `data/`. The backend also builds it on startup if
  it is missing. Set `UNDERCOVER_DB` to use another file.
- `npm run dev`: start the backend on port 8000 and the dashboard on http://localhost:5173.
- `uv run -m agent`: with the backend running, work every waiting claim in queue order, one line each.
- `uv run -m agent CLM-1001`: work one claim, including one left in progress.
- `npm run check`: every check, including the end-to-end tests.

## Known limits

- The dashboard stops refreshing a claim once it is decided or held, so a remark the agent makes after
  recording its decision shows on the next visit to the claim, not live.
