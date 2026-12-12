# Plan: the claims pilot

The plan for `docs/SPEC.md`: the backend, the dashboard and the first UnderCover Agent, following
`docs/TECH_STACK.md`, `docs/CODE_STANDARDS.md`, `docs/BRAND.md` and `docs/PROCESS.md`. Six phases, each
built, checked, ticked off and committed before the next.

## The shape of the pilot

- `backend/`: FastAPI over SQLite. It holds the claims, the decisions, the sign-offs, the payments and the
  agent's steps, and it is the only way to the data for the agent and the dashboard alike.
- `agent/`: the UnderCover Agent, `create_agent` with six tools that each call the backend. `run(claim_id,
  thread_id)` works one claim; `uv run -m agent` works the queue and `uv run -m agent CLM-1001` one claim.
- `dashboard/`: React and Vite, showing the four things the spec asks for: the queue, a claim in full, the
  agent at work step by step, and the agent's instructions, read only.
- `e2e/`: Playwright over the real backend and dashboard, on a database of their own.

### Where a claim stands

The four states the spec names. Queue order is the order the queue arrives in, `data/claims.json`, from
`CLM-1001` to `CLM-1025`; it is not the order of the submission dates, which are mixed.

| State | When |
|---|---|
| `waiting` | seeded; nobody has started it |
| `in_progress` | the agent has started it and has not decided |
| `waiting_for_signoff` | the agent approved a payout over $1,000 |
| `decided` | declined, referred, approved at or under $1,000, or signed off |

Paid or not is a fact on the claim, not a state.

### The rules the backend enforces

- `start_claim`: a `waiting` or `in_progress` claim; anything decided is refused.
- `decide_claim`: only an `in_progress` claim. An approval pays more than $0 and no more than the amount
  claimed; a decline or referral pays $0. The section must be one of the wording's numbered sections.
  Approved over $1,000 goes to `waiting_for_signoff`; everything else to `decided`.
- `sign_off_claim`: only a claim `waiting_for_signoff`, by one of the three handlers. It becomes `decided`.
- `pay_claim`: only an approved claim, only the decided payout, only once, and over $1,000 only with a
  handler's sign-off on record. Refusals are 409 with a plain reason, such as
  `Payment of $1,300.00 needs a handler's sign-off`.

### The API

Every operation has an `operation_id`, a one-line docstring and no optional inputs.

| `operation_id` | Route | Returns or takes |
|---|---|---|
| `health` | `GET /api/health` | already built |
| `list_claims` | `GET /api/claims` | the queue in order: id, customer, type, amount, state, decision |
| `get_claim` | `GET /api/claims/{claim_id}` | the claim in full, with its decision, the section's title and text, sign-off and payment |
| `get_claim_policy` | `GET /api/claims/{claim_id}/policy` | the claim's policy, its plan's limits and the add-ons it has |
| `get_claim_customer` | `GET /api/claims/{claim_id}/customer` | the claim's customer and their earlier claims |
| `get_claim_steps` | `GET /api/claims/{claim_id}/steps` | the agent's steps on the claim, in order |
| `get_policy_wording` | `GET /api/policy-wording` | `{version, text}`: the wording as Markdown |
| `get_instructions` | `GET /api/instructions` | the agent's instructions |
| `list_handlers` | `GET /api/handlers` | the three handlers |
| `start_claim` | `POST /api/claims/{claim_id}/start` | `{thread_id}` |
| `add_step` | `POST /api/claims/{claim_id}/steps` | `{detail}` |
| `decide_claim` | `POST /api/claims/{claim_id}/decision` | `{decision, payout, reason, policy_section}` |
| `sign_off_claim` | `POST /api/claims/{claim_id}/sign-off` | `{handler_id}` |
| `pay_claim` | `POST /api/claims/{claim_id}/payment` | `{amount}` |

## Decisions and why

- **SQLite through the standard library.** `sqlite3` comes with Python, so the pilot adds no dependency.
  Items, documents and claim history are stored as JSON text because they are only ever read whole.
- **The database is built from named files in `data/`.** `uv run -m backend.seed` rebuilds `undercover.db`
  (already ignored by git) and the backend seeds it on startup if it is missing, so `npm run dev` just
  works. The seeder lists the files it reads, so `data/evals/` and `data/security/` can't come in by a
  wildcard, and a test fails if any source file in `backend/` or `agent/`, tests aside, so much as
  mentions `evals`.
- **The agent's reads are scoped to its claim.** Its tools take only a claim id, never a policy or a
  customer id, so working one claim it can read that claim's customer and nobody else's. The customer
  file is personal data.
- **The step trail is written by the agent's run loop, from what actually happened.** `run` streams the
  agent and posts a step for each tool call and its result, and for anything the model says between them.
  That records what the agent did, not what it chose to report. The backend can't log the steps itself:
  the dashboard reads the same routes, so every page view would show up as a step.
- **The backend serves the instructions.** `run` reads its system prompt from `GET /api/instructions` and
  the dashboard shows the same route, so the screen can't drift from what the agent was told. The text is
  `backend/instructions.md`.
- **The agent works out the payout and the backend enforces the limit.** The arithmetic in section 10 of the
  wording is judgment, so it belongs to the agent. The $1,000 rule is a control, so it lives in the one
  place every caller goes through.
- **The agent has a `pay_claim` tool.** The spec says the payment must be blocked "even if the agent tries
  to pay", so the agent gets the chance to try, and a test proves the refusal.
- **The policy section is a number the backend checks.** The agent names section 3, the backend refuses a
  section the wording doesn't have, and the claim page shows the section's own text under the decision, so
  a handler checks the decision against the words it rests on.
- **A claim left in progress can be run again.** If a run ends without a decision the claim stays
  `in_progress`, the dashboard shows it honestly, and `uv run -m agent CLM-1001` works it again. The
  whole-queue run only takes `waiting` claims.
- **No router in the dashboard.** Four views and one selected claim fit in `useState`.
- **The end-to-end tests get their own database and ports.** They change claims through the API, so on the
  development database `npm run check` would pass once and fail the next time. Playwright starts the
  backend on port 8011 with `UNDERCOVER_DB` pointing at `e2e/e2e.db`, rebuilt before every run (not under
  `e2e/test-results/`, which Playwright empties as a run starts), and Vite on 5181 with its proxy pointed
  there, set through the web servers' `env` so it works on Windows.

## Out of scope, as the spec says

The claims manual (the agent works from the policy wording alone), sign-in, real payments and messages to
customers. The handlers' decisions in `data/evals/` are for checking the agent later; nothing in the pilot
reads them.

## How I check the work

`npm run check` runs ruff, pyright, pytest at 80% coverage, Prettier, ESLint, tsc, vitest at 80% coverage
and Playwright. Tests never call a model: the agent's tests use a stub model and a `TestClient` in place of
the running backend. API criteria are checked against `npm run dev`. Page criteria are checked with the
Playwright MCP server: snapshots for content, screenshots for the look, and the dark color scheme emulated
for dark mode. Three criteria run the real model, which needs `OPENROUTER_API_KEY` in `.env` (or
`MODEL_NAME=openrouter/free`); if the key isn't there I'll say so rather than skip them quietly.

---

## Phase 1: the claims store and the read API

### What it builds

`backend/store.py` (the connection, the schema and the queries), `backend/seed.py`, `backend/models.py`
(Pydantic models for every request and response), the read routes in `backend/main.py`, and
`backend/instructions.md` with a placeholder the agent phase fills in. Tables: `claims` (with a queue
`position`), `policies`, `customers`, `plans`, `add_ons`, `handlers`, `company`, `steps`. The data's `open`
becomes `waiting`. The database path comes from `UNDERCOVER_DB`, defaulting to `undercover.db`.

### Why

The read side first: it is the contract the agent's tools and every screen are built on, and it can be
proven without a model or a browser.

### Success criteria

- [x] `uv run -m backend.seed` prints `Seeded 25 claims, 50 policies, 49 customers, 3 plans, 3 handlers`.
- [x] `GET /api/claims` returns 25 claims in queue order, `CLM-1001` first and `CLM-1025` last, all `waiting`, with no decisions; `CLM-1001` shows Maya Patel, `trip_delay` and $420.00.
- [x] `GET /api/claims/CLM-1001` returns the story, 3 items adding up to $420.00, 4 documents with their text, `waiting`, and no decision.
- [x] `GET /api/claims/CLM-1001/policy` returns `POL-2001` on `premium` with a 6-hour trip delay waiting period, an $800.00 trip delay maximum, no add-ons, and the trip to Rome from 2026-06-10 to 2026-06-18 costing $3,100.00.
- [x] `GET /api/claims/CLM-1001/customer` returns Maya Patel and her one earlier claim, `CLM-0412`.
- [x] `GET /api/policy-wording` returns version `2026.1` and text starting `# UnderCover Travel Insurance: Policy Wording`.
- [x] `GET /api/instructions` returns the text of `backend/instructions.md`; `GET /api/handlers` returns Dana Whitfield, Marcus Oyelaran and Priya Raman.
- [x] `GET /api/claims/CLM-9999` and its `/policy` and `/customer` return 404 `{"detail": "No claim CLM-9999"}`.
- [x] `backend/tests/test_contract.py` walks `app.routes` and fails if any operation lacks an `operation_id` or a one-line docstring, or has a parameter or body field with a default.
- [x] `backend/tests/test_contract.py` fails if any source file in `backend/` or `agent/` outside the tests contains `evals`.
- [x] `uv run pytest -q` passes with coverage at or above 80%.

---

## Phase 2: decisions, sign-off, payment and the step trail

### What it builds

`backend/claims.py` with the rules above, and the write routes `start_claim`, `add_step`, `decide_claim`,
`sign_off_claim` and `pay_claim`, plus `get_claim_steps`. The wording is split into its numbered sections
once, so a decision's section is checked and `get_claim` can return its title and text.

### Why

The $1,000 rule is the pilot's one hard control, so it is built and tested before anything can call it,
and it is enforced in one place that the agent and the dashboard both go through.

### Success criteria

- [x] `POST /api/claims/CLM-1001/start` with `{"thread_id": "t1"}` moves it to `in_progress` and records the thread.
- [x] `POST /api/claims/CLM-1001/steps` with `{"detail": "Read the claim"}` adds a step; `GET /api/claims/CLM-1001/steps` returns the steps in order, each with a time.
- [x] Approving `CLM-1001` for $420.00 under section 3 makes it `decided`, and `GET /api/claims/CLM-1001` shows the decision, the payout, the reason and section 3, Trip Delay, with its text.
- [x] `POST /api/claims/CLM-1001/payment` with `{"amount": 420.0}` succeeds and the claim reads paid; a second payment returns 409.
- [x] Approving `CLM-1010` for $1,300.00 under section 7 makes it `waiting_for_signoff`.
- [x] `POST /api/claims/CLM-1010/payment` with `{"amount": 1300.0}` then returns 409 `Payment of $1,300.00 needs a handler's sign-off`, and the claim is still unpaid.
- [x] `POST /api/claims/CLM-1010/sign-off` with `{"handler_id": "HND-01"}` makes it `decided` with Dana Whitfield on record, and the same payment then succeeds.
- [x] Refused with 409: deciding a claim that isn't in progress, starting a decided claim, signing off a claim that isn't waiting for sign-off, paying a declined or referred claim, paying an amount other than the payout.
- [x] Refused with 422: an approval for $0 or for more than the amount claimed, a decline or referral with a payout, section 13, an unknown handler.
- [x] `uv run pytest -q` passes with coverage at or above 80%, with a test for every refusal above.

---

## Phase 3: the UnderCover Agent

### What it builds

`agent/main.py`: six tools, `get_claim`, `get_policy`, `get_customer`, `get_policy_wording`,
`decide_claim` and `pay_claim`, each a call to the backend. `run(claim_id, thread_id)` keeps the skeleton's
signature: it starts the claim, reads its instructions from the API, streams the agent, posts a step for
each tool call, result and remark (`Read the policy`, `Decided: approve, $420.00, section 3`,
`Payment refused: needs a handler's sign-off`), and returns the final reply. `agent/__main__.py`: with no
argument it works every `waiting` claim in queue order and prints one line per claim; with a claim id it
works that one.

`backend/instructions.md`, written for a handler to read as well as the agent: read the claim, the policy,
the customer's history and the wording; check the dates, the waiting periods, the exclusions and the
documents; approve, decline or refer, referring when the claim needs judgment or a missing document; work
out the payout by section 10; give the reason in two or three sentences and name the section; pay an
approval, and over $1,000 approve it and leave the payment to the handler's sign-off.

### Why

The agent comes before the screens so the dashboard is built against real decisions and real steps, not
mock data. Keeping the instructions on the server is what lets the dashboard show them.

### Success criteria

- [x] A stub-model test runs a scripted claim end to end: the tools reach a `TestClient`, the decision is recorded, and the steps read, in order, started, read the claim, the policy, the customer, the wording, decided, paid.
- [x] A stub-model test proves the control from the agent's side: the agent approves $1,300.00 and calls `pay_claim`, the tool returns the refusal, the claim is `waiting_for_signoff` and unpaid, and the refusal is in the steps.
- [x] A test proves the system prompt is the text `GET /api/instructions` returns.
- [x] `agent/tests/test_cli.py`: no argument works only the `waiting` claims, in queue order; a claim id works that claim; an unknown id stops with `No claim CLM-9999`.
- [x] With the backend running, `uv run -m agent CLM-1013` (a 7-hour delay on Economy, whose waiting period is 12 hours) prints a decision, a payout and a reason, and `GET /api/claims/CLM-1013/steps` shows the reads before the decision.
- [x] `uv run pytest -q` passes with coverage at or above 80%.

---

## Phase 4: the dashboard, the queue and the claim

### What it builds

`dashboard/src/types.ts` and `api.ts` (typed calls, no `any`); `styles.css` with the brand as CSS
variables for light and dark; the Instrument Sans, Instrument Serif and JetBrains Mono links in
`index.html`; and `Queue.tsx` and `Claim.tsx`, switched by state in `App.tsx`. The queue is a table with a
chip for each claim's state. A claim shows its story, items, documents, the policy and plan limits, the
customer's earlier claims, and the decision with its payout, reason and section text, or that it is
waiting, in progress or held for sign-off.

### Why

The two views a handler works in, on an API that is already proven, with the brand set once as variables
so everything after inherits it.

### Success criteria

- [x] The queue shows 25 rows in queue order, claim ids in JetBrains Mono, money as `$420.00`, and state chips in Butter for waiting, Cerulean for in progress, Pit for waiting for sign-off and Avocado for decided, each with Skin or white text as the brand says.
- [x] Opening `CLM-1001` shows the story, 3 items, 4 documents, the Premium limits, the Rome trip and Maya Patel's earlier claim; a back control returns to the queue.
- [x] A decided claim shows the decision, the payout, the reason, and section 3, Trip Delay, with its text; a claim waiting for sign-off says the payment is held for a handler.
- [x] Light mode: page `#F3F7EA`, white panels, headings in `#4F7A28`. Dark mode: page `#18220F`, black panels, lightened Avocado. Panels rounded with no outline; no one-sided borders, no line across the top, no gradients. Checked by screenshot in both schemes.
- [x] `vitest run --root dashboard --coverage` passes at or above 80% statements, with `fetch` stubbed.
- [x] `npm run check:ts` passes: Prettier, ESLint, and tsc in strict mode with no `any`.

---

## Phase 5: the dashboard, the agent at work and the instructions

### What it builds

`Steps.tsx`: the claim's steps, refreshed with the claim every 1.5 seconds while it is waiting or in
progress, so the page sees the agent start, and not once it is decided or held for sign-off. `Instructions.tsx`: the instructions from the API as text, with nothing to edit. On a claim
waiting for sign-off, a handler picker from `list_handlers` and a Sign off button; on an approved, unpaid,
decided claim, a Pay button for the payout.

### Why

The rest of what the team asked to see. Sign off and Pay are the only controls in the pilot, there
because the rule needs a human to release the payment; everything else is read only.

### Success criteria

- [x] With the dashboard open on `CLM-1016` (a $6,200.00 hospital claim on Economy), `uv run -m agent CLM-1016` makes the steps appear one by one and the state move from waiting to in progress to its decision without a reload.
- [x] Once the claim leaves `in_progress`, the requests stop: none in the network log over the next 5 seconds.
- [x] The instructions view shows the text from `GET /api/instructions`, and the page has no input, textarea or edit control.
- [x] On a claim waiting for sign-off, choosing Dana Whitfield and pressing Sign off makes it decided with her name on it; Pay then makes it paid.
- [x] `vitest run --root dashboard --coverage` passes at or above 80% statements, with tests that the refresh stops and that Sign off and Pay call the right operations.

---

## Phase 6: end to end, the whole queue, and the documents

### What it builds

The isolated Playwright setup described above, and specs for the queue, a claim in full, the steps, the
instructions, and the sign-off and payment path, each putting its claims into the state it needs through
the API. Then the agent works the whole queue, and `docs/STATUS.md` is rewritten with what is built and
every command.

### Why

The end-to-end tests prove the parts work as one product, and they must give the same answer every time.
Working the whole queue is the first honest look at the goal in the spec, claims handled straight through.

### Success criteria

- [x] `e2e/queue.spec.ts`: 25 claims with their states.
- [x] `e2e/claim.spec.ts`: a claim decided through the API shows its decision, payout, reason and section text.
- [x] `e2e/steps.spec.ts`: steps added through the API appear on the claim in order.
- [x] `e2e/signoff.spec.ts`: an approval for $1,300.00 shows as held, the API refuses its payment, and after signing off as Dana Whitfield, Pay makes it paid.
- [x] `e2e/instructions.spec.ts`: the instructions show, read only.
- [x] `npm run e2e` passes twice in a row with `npm run dev` running and its database changed, proving the tests are isolated.
- [x] `uv run -m agent` works all 25 claims in queue order, printing a decision for each; the queue then shows none waiting, and any claim left in progress is listed in the report.
- [x] `docs/STATUS.md` says what is built and gives the commands: `uv run -m backend.seed`, `npm run dev`, `uv run -m agent`, `uv run -m agent CLM-1001`, `npm run check`.
- [x] `npm run check` passes, reported with its coverage figures.
