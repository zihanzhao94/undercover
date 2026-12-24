# Code standards

## General

1. Keep it simple, do not overcomplicate.
2. Comments only when necessary.
3. Be concise: a short README and no emojis.
4. IMPORTANT: avoid overly defensive code. Handle exceptions only when necessary.
5. Use uv: ALWAYS `uv run`, NEVER `python3`.
6. TypeScript: strict mode, never `any`.

## Structure

7. One way to reach the backend. The agent calls it only through `agent/api.py` and the dashboard only through `dashboard/src/api.ts`, with one function for each operation, named after it. The base URL and each path are written there and nowhere else.
8. Each module has one job, which its name tells you, and modules depend on each other in one direction. If a module needs a helper from inside another one, the helper is in the wrong place: move it.
9. A rule about claims, payments or runs lives in the backend, where nothing can get around it. The agent and the dashboard ask for the answer and don't work it out again.
10. Use what the framework already has before writing your own. Check the documentation of the installed version first: FastAPI dependencies, LangChain's `context_schema`, `ToolRuntime` and middleware, React hooks.
11. A function does one job. Split it when setting up, doing the work and reporting are mixed together.
12. Existing code is no excuse. When you extend something that breaks these standards, fix it first.

## Agents

13. Keep the parts apart: `agent/api.py` is the backend's API, `agent/tools.py` holds every tool and the context the tools read, `agent/harness.py` builds and runs the agents, and `agent/work.py` is the work they're used for.
14. A tool takes from the model only what the model has to decide. What the code already knows, such as which claim is being worked, comes from the context.
15. Instructions give an agent its goal, what it works from, its limits and what done looks like. They never script the steps. If something must always happen, or happen in a set order, the code does it.
