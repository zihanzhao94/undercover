# Process

`uv sync` and `npm install` at the repo root install everything, including a git pre-commit hook. `npm run dev` starts the backend and the dashboard.

`npm run check` runs every check:

- Python: ruff (lint and format), pyright, and pytest with 80% coverage
- TypeScript: ESLint, Prettier, tsc, and vitest with 80% coverage
- Playwright end-to-end tests

The pre-commit hook runs the format, lint, type and unit test checks on every commit.

## Planning

When asked to plan, as in "Please plan the pilot", write the plan to `docs/PLAN.md` and write no code.

- Start with the design: the modules, the one job of each, and which depends on which. Check it against `docs/CODE_STANDARDS.md`, and describe an agent's instructions by their goal, never as steps.
- Split the work into phases, usually 5 or 6, each building on the last.
- Give each phase detailed success criteria that you can verify yourself: tests that pass, commands and their output, API calls and their responses, and pages you check in the browser with the Playwright MCP server. Write each one as a checkbox.
- Then stop and wait until you are asked to implement the plan.

## Implementing

When asked to implement the plan, as in "Please implement the plan for the pilot", build every phase in order without stopping. For each phase:

1. Build it, with tests.
2. Check every success criterion and fix whatever fails.
3. Review the changes, as described below, and fix what the review finds.
4. Tick off its criteria in `docs/PLAN.md` and update `docs/STATUS.md`.
5. Commit. The pre-commit hook runs the checks; if it fails, fix the problem and commit again.

When the last phase is done, review the whole build in the same way. Then run `npm run check` and report the results, with what the reviews found and what you changed.

## Reviewing

Passing checks show that the code works, not that it's fit to merge. So every code change is reviewed before it's committed, as a strict senior engineer would review a pull request.

- Judge the code against `docs/CODE_STANDARDS.md`, not against the code around it.
- Answer these with files and line numbers, since a count is harder to skim than an opinion:
  1. How many URLs and paths are written outside the two API modules?
  2. Which modules import from which? Does any use a helper that belongs inside another?
  3. Does the agent or the dashboard work out a rule that the backend should answer?
  4. What does the code do by hand that the framework already offers?
  5. Do any instructions list steps?
  6. Which functions do more than one job?
- Fix everything that would block the merge. If you disagree with a finding, say so in your report.
- For a large change, ask for a fresh reviewer that didn't write the code.

## Rules

- Add tests with each change. Tests never call a model; use a stub model.
- Outside a plan, commit each change once you have checked and reviewed it.
- Run `npm run check` before you hand work over.
- Never use `git commit --no-verify`.
- Never lower a threshold, turn off a rule or exclude a file to get a green run. If a rule looks wrong, stop and ask.
- Keep `docs/STATUS.md` up to date.
- Never push.
- Don't open `data/evals/` unless you're asked to.
- Everything must work on Windows: write `package.json` scripts as `uv run` commands or `.mjs` files.
