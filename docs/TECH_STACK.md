# Tech stack

- `backend/`: FastAPI and SQLite. Every API operation has an `operation_id`, a one-line docstring and no optional inputs. Paying a claim is a separate operation that takes the amount.
- `agent/`: two agents built with LangChain's `create_agent` on OpenRouter. The queue agent plans a run and hands out its claims, with the tools `list_claims`, `save_todos` and `work_claim`. The claim agent works one claim from a clean start, through one entry point that takes a claim id and a thread id. It looks its rules up with `list_sections` and `get_section`. Its tools read the claim they work on from LangChain's context, so the model can't name another. The agent reaches claims, its instructions, and the sections of the policy wording and the claims manual only through the backend's API, at the address in `UNDERCOVER_API` or on port 8000. LangChain's middleware retries model calls, limits how many an agent can make, records each step, and sends the queue agent back if it misses a claim. Both agents use `deepseek/deepseek-v4.1-flash` with low reasoning effort by default, or the model in the environment variable `MODEL_NAME` if set, such as `openrouter/free`.
- `dashboard/`: React, Vite and TypeScript.
- `e2e/`: Playwright tests.
- `data/`: the business data the backend starts from. The agent never sees `data/evals/`, which holds the answer key.

Python 3.12 with uv, all in the root `pyproject.toml`. Node 26. The OpenRouter key is `OPENROUTER_API_KEY` in `.env`.
