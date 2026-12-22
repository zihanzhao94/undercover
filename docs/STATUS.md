# Status

The claims pilot in `docs/PLAN.md` is built. The agent's harness in `docs/PLAN_HARNESS.md` is under way: phases 1 to 4 of 5 are done.

## Running it

- `npm run dev` starts the backend on port 8000 and the dashboard on http://localhost:5173.
- `uv run -m backend.seed` rebuilds the database from `data/`, putting every claim back in the queue.
- `uv run -m agent` runs the queue: the agent plans a to-do list, works every waiting claim, and prints a line for each and then its summary.
- `uv run -m agent --cap 5` does the same for at most five claims and leaves the rest waiting.
- `uv run -m agent CLM-1001` works one claim, with a second try if the first fails. It makes no to-do list.

All three use the real model through OpenRouter. Run one at a time, because each starts by putting right what an interrupted run left behind. Ctrl-C stops a queue run once the claim in hand is finished.

## Built

- `backend/`: SQLite database seeded from `data/` (never `data/evals/`), at `undercover.db` or the path in `UNDERCOVER_DB`, created on startup when missing. Read operations: `health`, `list_claims`, `get_claim`, `get_policy`, `get_claim_history`, `list_handlers`, `list_steps`, `get_instructions`. Workflow operations: `start_claim`, `record_step`, `record_decision`, `pay_claim`, `sign_off_claim`. A claim moves from waiting to in progress to decided, or to waiting for sign-off when an approval pays over the limit in `company.json`. `pay_claim` refuses such a payout with a 403 until a handler signs off, and signing off pays it. `get_instructions` serves the agent's instructions from `backend/instructions/`. A test checks that every operation follows the API rules.
- `backend/`, for the harness: `list_sections` and `get_section` serve the 12 sections of the policy wording and the 14 of the claims manual. `fail_claim` puts a claim back in the queue after one failure and leaves it for a handler after two. In `backend/runs.py`, `start_run`, `save_todos`, `finish_run` and `get_latest_run` keep each run of the queue with its to-do list, whose items take their state from the claims. `start_claim` and `save_todos` enforce the run's cap, and `recover_claims` puts claims from an interrupted run back in the queue.
- `agent/`: `run(claim_id, thread_id)` works one claim with a new agent and says in a line how it went. The agent has seven tools named after backend operations: `get_claim`, `get_policy`, `get_claim_history`, `list_sections`, `get_section`, `record_decision` and `pay_claim`. It looks up the sections it needs, and each one read is recorded as a step, like every tool call, result and message. Model calls time out after 120 seconds and are tried up to four times, with at most 30 calls a claim. A claim that ends without a decision is recorded as failed, and an approval the agent didn't pay is paid. `agent/backend.py` sends every request to the backend, tries again after a temporary failure, and first checks whether a write whose answer was lost went through.
- `agent/queue.py`: `work_queue(claim_cap)` runs the queue with a second agent, whose tools are `list_claims`, `save_todos` and `work_claim`. It sees a line for each claim and never a claim's story or documents. `work_claim` hands a claim to a new claim agent, one at a time. If the queue agent finishes with claims it should still work, middleware sends it back, up to three times without progress. A run ends `completed` only when nothing within its cap was missed, and otherwise `incomplete`, with the reason and the claims still waiting in its summary.
- `dashboard/`: the queue (`/`), with counts by state, the current or latest run with its to-do list, progress and summary, and a line per claim. A claim in full (`/claims/:claimId`), with its policy, earlier claims, the decision and payment, the sections the agent read, its steps as it works, including why a try failed, and a sign-off form for a held payout. The agent's instructions for running the queue and for working a claim (`/instructions`), read only. The queue and a claim page refresh every two seconds. Styled to `BRAND.md` in light and dark mode.
- `e2e/`: tests of the three pages, the agent's steps appearing on a claim page, a handler signing off a held payout, a run's to-do list being ticked off, and a claim left for a handler. The tests run in parallel, each on its own claims. Playwright runs its own backend on port 8001 with `e2e/undercover.db`, and its own dashboard on port 5174, so it can run next to `npm run dev`.

## Last live run

On December 22, 2026, with `deepseek/deepseek-v4.1-flash`, three claims that need the manual were run by name. CLM-1019 was referred as a third claim in 12 months, CLM-1020 (the monkey) was approved for $240 and CLM-1022 (meals without receipts) for $155.

Before the harness, on September 27, 2026, `uv run -m agent` with `openai/gpt-6-luna` worked all 25 claims in 2 minutes 47 seconds: 17 approve, 5 decline and 3 refer. Three approvals were over $1,000 and waited for sign-off (CLM-1003, CLM-1008 and CLM-1011), and every other approval was paid its payout. These decisions have not yet been scored against the handlers' decisions in `data/evals/`.
