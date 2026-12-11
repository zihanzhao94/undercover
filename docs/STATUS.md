# Status

The pilot is being built phase by phase from `docs/PLAN.md`.

## Built

- `backend/`: FastAPI over SQLite, built from the business data in `data/`. The read API: the queue, each
  claim in full, its policy and plan, its customer and their earlier claims, the policy wording, the
  agent's instructions and the handlers.
- The rules: start, decide, sign off and pay, in `backend/claims.py`. An approval over $1,000 waits for a
  handler's sign-off, and the backend refuses to pay it until then, whoever asks. Each claim has a trail
  of steps.
- `agent/`: the UnderCover Agent. `create_agent` with six tools that call the backend: read the claim, the
  policy, the customer and the wording, decide, and pay. `run(claim_id, thread_id)` takes the claim,
  reads its instructions from the backend (`backend/instructions.md`), and adds each tool call, result and
  remark to the claim's trail as it goes.
- `dashboard/`: React and Vite in the UnderCover brand, light and dark. The queue, with a chip for where
  each claim stands and a count of each state, refreshed every 3 seconds. A claim in full: the story, the
  items, the documents, the policy and plan limits, the customer's earlier claims, and the decision with
  its payout, reason and the text of the policy section it rests on. The agent's steps on the claim,
  refreshed every 1.5 seconds while the claim is waiting or in progress. Sign off (choosing a handler) on a
  claim waiting for sign-off, and Pay on an approved, unpaid claim; everything else is read only. The
  agent's instructions, read only, as the backend serves them.

## Commands

- `uv run -m backend.seed`: rebuild `undercover.db` from `data/`. The backend also builds it on startup if
  it is missing. Set `UNDERCOVER_DB` to use another file.
- `npm run dev`: start the backend on port 8000 and the dashboard on port 5173.
- `uv run -m agent`: with the backend running, work every waiting claim in queue order.
- `uv run -m agent CLM-1001`: work one claim, including one left in progress.
- `npm run check`: every check.
