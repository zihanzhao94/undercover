# Plan: the agent's harness

This plan builds `docs/HARNESS.md` on top of the pilot, in five phases. Each phase leaves `npm run check` green, updates `docs/STATUS.md` and is committed before the next one starts.

When it's done, one command works the whole queue. A queue agent plans a to-do list and hands each claim to a fresh claim agent. The claim agent looks up the sections of the policy wording and the claims manual that it needs. Failures are retried or left for a handler, and the dashboard shows all of it.

## Where each request is met

1. **One run works the whole queue**: phase 3, with the named claim in phase 2.
2. **A to-do list we can watch**: stored in phase 1, maintained by the agent in phase 3 and shown in phase 4.
3. **A fresh helper for each claim**: phase 2.
4. **The claims manual, looked up**: sections in phase 1, the agent's use of them in phase 2, the claim page in phase 4, `docs/SPEC.md` in phase 2.
5. **Problems are put right automatically**: the backend's rules in phase 1, retries in phase 2, the check for missed claims in phase 3.
6. **The model**: phase 2.
7. **Instructions we can read**: the claim instructions in phase 2, the queue instructions in phase 3.

## Design

### Two agents

- **The queue agent** runs the queue. Its tools are `list_claims`, `save_todos` and `work_claim`. It never sees a claim's documents, only one line per claim, so its steps stay cheap however long the run is.
- **The claim agent** works one claim. Its tools are `list_sections`, `get_section` and the pilot's five: `get_claim`, `get_policy`, `get_claim_history`, `record_decision` and `pay_claim`. `work_claim` creates a new one each time, with its own thread, its instructions and the claim id.
- Both use LangChain's `create_agent`, which we already have, with its middleware for retries and limits. The tech stack rules out another agent framework.

### Commands

- `uv run -m agent` works every waiting claim.
- `uv run -m agent --cap 5` works at most five and leaves the rest waiting.
- `uv run -m agent CLM-1001` works one claim, with a second try if the first fails. It skips the queue agent, so it makes no to-do list.

A queue run prints one line per claim as it finishes, then the summary. If nothing is waiting it says so without calling a model.

### Claim states

The four from the pilot stay, and one is added: `left_for_handler`, labeled "Left for a handler" and shown in Raspberry. It isn't recorded as a referral, because the agent never reached a decision.

- First failure before a decision: `in_progress` → `waiting`.
- Second failure: `in_progress` → `left_for_handler`.
- On interruption, return unfinished claims to `waiting` without counting a failure. After a crash, recover them before the next queue or named run checks for work.

### The to-do list

The queue agent chooses the claims, order and notes. Its `list_claims` tool also returns the current to-do list so it can revise the plan after a failure. The backend updates each item as the agent works, without extra model calls.

- `waiting` shows as to do
- `in_progress` shows as in progress
- `decided` and `waiting_for_sign_off` show as done
- `left_for_handler` shows as left for a handler

### The cap

Count distinct claims started in this run. When `work_claim` starts a claim, the backend checks the active run, list membership and cap, then marks the item as started in the same transaction. A failed claim keeps its place even when back in `waiting`. Retrying it costs no extra place.

`save_todos` rejects duplicates, lists over the cap, new entries that aren't waiting and removal of any started item. The agent can reorder the list and replace unstarted items.

### Looking up the wording and the manual

- Seeding splits both documents at their numbered headings: 12 sections of wording and 14 of the manual.
- `list_sections` is the table of contents. It gives each section's title and its bold topics, so "Wild animals" is visible under manual section 7.
- `get_section` returns one section in full. With 26 sections a contents list is enough, so there is no search.
- Each section read is recorded as a step of a new kind, `section_read`, which is what the claim page lists.

### Instructions

Two files, `backend/instructions/queue.md` and `backend/instructions/claim.md`, replace `backend/instructions.md`. They are written from the wording and the manual only. `data/evals/` stays unopened.

- **Claim**: read the claim, every document, the policy and the claim history. List the sections, then read the benefit's section, the plan limits, the exclusions, and the manual's sections on documents, interpretation and repeat claims. Read others when they apply, such as meals without receipts. The wording comes first and the manual settles what it leaves open. Record one decision, then pay an approval.
- **Queue**: list the waiting claims, choose an order, save the to-do list, work each claim, try failed ones again, and finish with a short summary for handlers.

### When things go wrong

- **A model call fails or times out**: a 120-second timeout, then up to three more tries with growing waits. All retries sit in the middleware, so waits don't multiply. OpenRouter can return an error inside a successful response, which the client's own retries miss. By default LangChain's middleware turns a final failure into an ordinary reply and ends quietly at its call limit, so both are set to raise the error instead.
- Retry timeouts, 429s and temporary 5xx errors up to three times. Treat a sign-off 403 as a held payment and return validation errors to the agent for correction.
- If a write may have succeeded, check the saved state before retrying. Match starts and failures by thread, deduplicate steps by a client-generated request ID and check the recorded decision or payment. A matching write counts as success. Report conflicting results.
- **The claim agent loops**: a limit of 30 model calls per claim, after which the claim fails. The queue agent has a limit too: 20 calls, plus 5 for each claim it may work.
- **It stops without a decision**: counts as a failure. In the pilot this left the claim in progress.
- **It fails after approving but before paying**: `work_claim` pays the approved amount. A run also does this at the start for any approval an earlier run left unpaid. Payouts over $1,000 still wait for sign-off.
- Before finishing, check for retries still due and waiting claims that fit unused places, including claims missing from the list. Send the agent back for any misses. Only mark the run `completed` when this check passes.
- If the queue agent fails or ignores three reminders without progress, return unfinished claims to `waiting` and mark the run `incomplete`. Show the reason and outstanding claim IDs within the cap in the summary.
- **The model asks for several claims at once**: a lock works them one at a time.

### Database and API

Add `sections`, `runs` and `todos`, with a started flag per to-do item. Add `failures` to `claims`. Keep `settings.policy_wording` through phase 1. Every operation follows the rules in `docs/TECH_STACK.md`.

- `list_sections`: `GET /api/sections`
- `get_section`: `GET /api/sections/{document}/{number}`
- `fail_claim`: `POST /api/claims/{claim_id}/failure`, body `{reason}`. Needs a claim in progress (409). Records the reason as an `error` step
- `recover_claims`: `POST /api/recovery`. Closes an interrupted run as `incomplete` and returns every `in_progress` claim to `waiting`, including one from a named run, which has no run record. Both commands call it first, and a named run calls it on Ctrl-C
- `start_run`: `POST /api/runs`, body `{claim_cap}`, where null means no cap. Closes any unfinished run as `incomplete` and returns only its `in_progress` claims to `waiting`
- `save_todos`: `PUT /api/runs/{run_id}/todos`, body `{todos: [{claim_id, note}]}`. Refuses a list that breaks the cap's rules (422)
- `finish_run`: `POST /api/runs/{run_id}/finish`, body `{status, summary}`
- `get_latest_run`: `GET /api/runs/latest`. The run with its status, list and summary, or null before the first run
- Changed: `start_claim` takes `{thread_id, run_id}`, where a null `run_id` means a named run, and `record_step` takes a `request_id`
- Changed: `get_instructions` returns the `queue` and `claim` instructions without the wording, and `list_claims` also says whether each claim is paid

### How the criteria are checked

"Stub" means a pytest test with a scripted model, which costs nothing. "Live" uses the real model through OpenRouter, always after `uv run -m backend.seed` and never on more than five claims. Browser checks use the Playwright MCP server.

## Phase 1: Backend for sections, failures and runs

Add the tables, the operations above and the new claim state. This comes first because both agents and the dashboard depend on it. `get_instructions` and the agent stay as they are until phase 2.

- [ ] `uv run -m backend.seed` rebuilds the database and also reports 26 sections
- [ ] `curl -s localhost:8000/api/sections` returns 12 wording and 14 manual sections, with "Wild animals" among the topics of manual section 7
- [ ] `get_section` returns manual section 9, "Repeat claims", in full, and an unknown document or number returns 404
- [ ] pytest: one failure gives `waiting` and two give `left_for_handler`, each with its reason recorded as an `error` step
- [ ] pytest: `fail_claim` returns 409 for a claim that is waiting or decided, and a claim left for a handler can't be started
- [ ] pytest: `save_todos` stores the list in order, and `get_latest_run` returns it with each of the four states as the claims change
- [ ] pytest: `save_todos` returns 422 for exceeding the cap, duplicates, adding unknown or decided claims, or dropping a started claim. Keeping a completed item while reordering succeeds
- [ ] pytest: the pilot's `get_instructions` still returns the wording, including section 10
- [ ] pytest: recovering an interrupted run returns only its `in_progress` claims to `waiting` with failure counts unchanged. Completed claims and held approvals keep their status
- [ ] pytest: a claim that failed once and is then decided refuses a second decision and a second payment with 409
- [ ] The OpenAPI rules test passes with the new operations
- [ ] `npm run check` passes

## Phase 2: The claim agent

Give the claim agent the section tools, new instructions, the new default model, and retries. Build `work_claim`, and use it for a named claim. Show the claim instructions on the instructions page. Update `docs/SPEC.md` so that decisions follow the wording and the manual, and add the model to `docs/TECH_STACK.md`.

- [ ] Switch `get_instructions`, the agent, dashboard and their tests to the new response together. Remove `settings.policy_wording` only after this switch
- [ ] Stub: the claim agent's first prompt is its instructions and the claim id, with no text from the wording or the manual
- [ ] Stub: working two claims in a row, the second agent's messages contain nothing from the first
- [ ] Stub: each section read appears in the claim's steps as `section_read`, with its document, number and title
- [ ] Stub: `work_claim` returns one line taken from the backend, such as `CLM-1001  approve  $420.00, paid`, or the claim id with what went wrong
- [ ] Stub: timeouts, provider errors, 429s and temporary 5xx errors are retried. A sign-off 403 and a 422 are returned without automatic retries
- [ ] Stub: lose the response after a successful start, step, failure, decision or payment. Each write takes effect once and no claim remains in progress
- [ ] Stub: an agent that stops without deciding, or passes 30 model calls, counts as a failure
- [ ] Stub: a named claim that fails is tried again, and after a second failure is `left_for_handler`
- [ ] Stub: an error after approval ends with one payment, and an approval over $1,000 stays unpaid and waits for sign-off
- [ ] pytest: the default model is `deepseek/deepseek-v4.1-flash` with low reasoning effort, and `MODEL_NAME` overrides it
- [ ] Live: CLM-1019 reads manual section 9 and refers the third claim in 12 months to Special Investigations with no payment
- [ ] Live: CLM-1020 reads manual section 7 and approves $240 for accidental loss to a wild animal without requiring a police report
- [ ] Live: CLM-1022 reads manual section 10 and approves $155 ($35 per day for two days of meals plus $85 for rebooking)
- [ ] `docs/SPEC.md` no longer lists the manual under "Not for now", and says the wording comes first
- [ ] `grep -rn evals backend agent dashboard/src` finds nothing
- [ ] `npm run check` passes

## Phase 3: The queue agent

Build the queue agent, its instructions and tools, the check for missed claims and the commands. It replaces the pilot's `work_queue` loop. Show the queue instructions on the instructions page.

- [ ] Stub: with no cap, a run works every waiting claim in the order the agent chose, not id order
- [ ] Stub: `--cap 2` works two claims and leaves 23 waiting, even when the agent asks for a third
- [ ] Stub: with `--cap 2`, A fails and returns to `waiting`, then B succeeds. The agent sees both saved items, cannot replace A with C or start C, and completes A on retry. C stays waiting
- [ ] Stub: a claim that fails twice is `left_for_handler`, and the run goes on to the next claim
- [ ] Stub: with `--cap 2` and only one item planned, the final check sends the agent back to work a second claim. The run ends `completed` with 23 still waiting
- [ ] Stub: after three ignored reminders the run ends `incomplete` and the summary names the missed claims within the cap
- [ ] Stub: the queue agent's messages never contain a claim's story
- [ ] Stub: two `work_claim` calls in one message run one after the other
- [ ] Stub: when the queue agent fails, the run is closed with the reason and no claim is `in_progress`
- [ ] Stub: with nothing waiting, the command says so and no model is called
- [ ] The stored summary matches the printed summary for both completed and incomplete runs
- [ ] `npm run check` passes

## Phase 4: The dashboard

- **Queue page**: a panel for the current run, or the latest one once it finishes. It shows progress such as "3 of 5 done", the to-do list in the agent's order with each item's state and note, and the summary. A fifth tile counts claims left for a handler.
- **Claim page**: a "Sections read" list, where each section opens to show its text. Failed attempts appear among the steps with the reason.
- **Instructions page**: finished in phases 2 and 3, and checked here.

The panel refreshes every two seconds, like the rest of the page.

- [ ] vitest covers the run panel before a run, during it and after it, with all four item states. An incomplete run shows the reason and missed claims
- [ ] vitest covers the fifth tile, the "Sections read" list and an `error` step
- [ ] e2e: the test stands in for the agent through the API. Without a reload the list appears, moves through in progress to done, and shows the summary
- [ ] e2e: a claim failed twice shows "Left for a handler" on the queue and on its own page
- [ ] e2e: the instructions page shows both the queue and the claim instructions, with nothing to edit
- [ ] Browser: the queue and claim pages match `docs/BRAND.md` in light and dark mode, with no console errors
- [ ] `npm run check` passes

## Phase 5: The live run and the documents

- [ ] Live: after `uv run -m backend.seed`, with `MODEL_NAME` unset, `uv run -m agent --cap 5` works five claims on the default model and prints five lines and a summary
- [ ] Live: afterwards `curl -s localhost:8000/api/claims` shows 20 claims `waiting` and none `in_progress`
- [ ] Browser, during that run: the to-do list fills in and is ticked off, and a claim's steps appear with the sections it read
- [ ] Live: every approval of $1,000 or less has one payment equal to its payout, and every larger one waits for sign-off with no payment
- [ ] `docs/SPEC.md` describes the queue run, the to-do list and claims left for a handler
- [ ] `docs/TECH_STACK.md` describes the two agents, the section tools and the default model
- [ ] `docs/STATUS.md` gives the three commands, what's built and the results of the live run
- [ ] `docs/PLAN.md` is unchanged
- [ ] `npm run check` passes

## Before building

- Phase 1 needs a reseed, which replaces `undercover.db` and its 25 worked claims. That file comes from another build and its tables don't match this code. Copy it to `undercover-before-harness.db`, which git ignores, to keep those results.
- `data/policy_wording_short_v2.md` is uncommitted and stays as it is. The product keeps using `data/policy_wording.md`.

## Not in this plan

- Scoring the agent against `data/evals/`, which is only opened when asked.
- Working claims in parallel, or two runs at once.
- A screen for handlers to decide the claims left for them. The brief doesn't ask for one, so for now they can see these claims but not act on them.
