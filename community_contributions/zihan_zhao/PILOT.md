# The UnderCover pilot, by Zihan Zhao

My build of the Week 1 Day 3 pilot, made with Claude Code working from `docs/SPEC.md`:
https://github.com/zihanzhao94/undercover/tree/week1day3-zihan

## What I built

I asked Claude Code to plan the pilot, reviewed the plan, then had it build the six phases in order. Each
phase was built with its tests, checked against its criteria, ticked off and committed on its own.

- **Backend:** FastAPI over SQLite. It is the only way to the data, for the agent and the dashboard alike,
  and it enforces the rules: an approval pays more than $0 and no more than the amount claimed, a payout over
  $1,000 waits for a handler's sign-off, and a claim is paid once, for exactly its payout.
- **Agent:** LangChain's `create_agent` on GPT-6 Luna through OpenRouter, with six tools that each call the
  backend. Its instructions live in the backend, so the dashboard shows exactly the text the agent works from.
- **Dashboard:** React and Vite in the avocado palette, light and dark. It shows the queue, a claim in full,
  the agent's steps as it works, and the instructions, read only. Handlers sign off and pay from a claim.
- **Checks:** 49 backend and agent tests at 99% coverage, 23 dashboard tests at 99%, and 5 Playwright tests
  on a database of their own. No test calls a model.

The agent worked the whole queue in about 10 minutes: 14 approved (11 paid, 3 waiting for sign-off),
5 declined and 6 referred, none left in progress.

## Takeaways

- **Put the controls in code and leave the judgment to the model.** The model decides; the backend refuses
  a payment over $1,000 without a sign-off, even when the agent tries.
- **Checkable success criteria make "done" clear.** Every criterion in the plan was a test, a command, an
  API response or a page to look at, so the agent could check its own work.
- **Short documents, each with one job.** The spec says what is needed, the plan how, and the status where
  things stand. When the agent's context ran out mid-build, those files were enough to pick up again.
- **Rules work best when a tool enforces them.** The pre-commit hook ran the checks on every commit, so a
  phase couldn't be committed until it passed.
