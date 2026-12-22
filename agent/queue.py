"""The UnderCover Agent, running the queue and handing out its claims."""

import signal
import uuid
from collections import Counter
from threading import Event, Lock
from typing import Any, TypedDict

from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware, hook_config
from langchain_core.messages import HumanMessage
from langchain_core.tools import BaseTool, tool

from agent import main
from agent.backend import BackendError, call_backend, finish_run

MAX_REMINDERS = 3


class TodoItem(TypedDict):
    """A claim to work, with a few words on why it has its place in the list."""

    claim_id: str
    note: str


def waiting_claims() -> list[Any]:
    """Return the claims waiting in the queue."""
    claims = call_backend("GET", "/api/claims")
    return [claim for claim in claims if claim["status"] == "waiting"]


def missed_claims() -> list[str]:
    """Return the claims the run should still work: those on its list, then others
    that are waiting, as far as its cap has room for them."""
    run = call_backend("GET", "/api/runs/latest")
    unfinished = ("to_do", "in_progress")
    todo = [t["claim_id"] for t in run["todos"] if t["state"] in unfinished]
    listed = {t["claim_id"] for t in run["todos"]}
    others = [c["claim_id"] for c in waiting_claims() if c["claim_id"] not in listed]
    cap = run["claim_cap"]
    return todo + (others if cap is None else others[: cap - len(listed)])


def count_outcomes() -> str:
    """Say how many of the run's claims were worked, and how each one ended."""
    run = call_backend("GET", "/api/runs/latest")
    listed = {t["claim_id"] for t in run["todos"]}
    outcomes = Counter(
        outcome(claim)
        for claim in call_backend("GET", "/api/claims")
        if claim["claim_id"] in listed
        and claim["status"] not in ("waiting", "in_progress")
    )
    counts = ", ".join(f"{count} {name}" for name, count in outcomes.items())
    return f"Claims worked: {outcomes.total()}" + (f" ({counts})." if counts else ".")


def outcome(claim: Any) -> str:
    """Name how a finished claim ended."""
    if claim["status"] == "left_for_handler":
        return "left for a handler"
    if claim["status"] == "waiting_for_sign_off":
        return "approved and waiting for sign-off"
    names = {"approve": "approved and paid", "decline": "declined", "refer": "referred"}
    return names[claim["decision"]]


def show_run() -> str:
    """Describe the run's cap and its to-do list, one line for each claim."""
    run = call_backend("GET", "/api/runs/latest")
    cap = f"a cap of {run['claim_cap']} claims" if run["claim_cap"] else "no cap"
    lines = [f"To-do list for this run, which has {cap}:"]
    lines += [f"{t['claim_id']}  {t['state']}  {t['note']}" for t in run["todos"]]
    return "\n".join(lines if run["todos"] else [*lines, "Nothing on it yet"])


def queue_tools(run_id: int, stopped: Event) -> list[BaseTool]:
    """Return the queue agent's tools for one run."""
    one_at_a_time = Lock()

    @tool
    def list_claims() -> str:
        """List the claims waiting in the queue, then this run's to-do list and cap."""
        claims = waiting_claims()
        lines = [f"Claims waiting: {len(claims)}"]
        lines += [
            f"{c['claim_id']}  submitted {c['submitted_on']}  {c['claim_type']}"
            f"  ${c['amount_claimed']:,.2f}  {c['summary']}"
            for c in claims
        ]
        return "\n".join([*lines, "", show_run()])

    @tool
    def save_todos(todos: list[TodoItem]) -> str:
        """Save the whole to-do list, in the order you will work it."""
        try:
            call_backend("PUT", f"/api/runs/{run_id}/todos", {"todos": todos})
        except BackendError as refusal:
            return f"Refused with status {refusal}"
        return show_run()

    @tool
    def work_claim(claim_id: str) -> str:
        """Give one claim on the to-do list to a new agent, and hear how it went."""
        with one_at_a_time:
            if stopped.is_set():
                return f"{claim_id}  not worked: the run was stopped"
            try:
                line = main.run(claim_id, str(uuid.uuid4()), run_id)
            except BackendError as refusal:
                return f"{claim_id}  not worked: {refusal}"
            print(line, flush=True)
            return line

    return [list_claims, save_todos, work_claim]


class CheckForMissedClaims(AgentMiddleware[Any, Any]):
    """Sends the agent back when it finishes with claims it should still work."""

    def __init__(self) -> None:
        super().__init__()
        self.missed: list[str] = []
        self.reminders = 0

    @hook_config(can_jump_to=["model"])
    def after_agent(self, state: Any, runtime: Any) -> dict[str, Any] | None:
        """Remind the agent of missed claims, until it makes no progress on them."""
        missed = missed_claims()
        self.reminders = self.reminders + 1 if missed == self.missed else 1
        self.missed = missed
        if not missed or self.reminders > MAX_REMINDERS:
            return None
        reminder = (
            f"You haven't finished. Still to work: {', '.join(missed)}. Add any that"
            " aren't on the to-do list, work them, then give your summary again."
        )
        return {"messages": [HumanMessage(reminder)], "jump_to": "model"}


def lead(run_id: int, claim_count: int, stopped: Event) -> str:
    """Run the queue with a new agent, and return its summary."""
    agent = create_agent(
        main.model(),
        tools=queue_tools(run_id, stopped),
        system_prompt=call_backend("GET", "/api/instructions")["queue"],
        middleware=[*main.safeguards(20 + 5 * claim_count), CheckForMissedClaims()],
    )
    task = f"Run the queue. This run can work {claim_count} claims."
    state = agent.invoke({"messages": [{"role": "user", "content": task}]})
    return state["messages"][-1].text or "The agent gave no summary."


def work_queue(claim_cap: int | None) -> None:
    """Run the queue once, printing a line for each claim and then the summary."""
    main.recover()
    claim_count = len(waiting_claims()[:claim_cap])
    if not claim_count:
        print("No claims are waiting.")
        return
    run_id = call_backend("POST", "/api/runs", {"claim_cap": claim_cap})["run_id"]

    stopped = Event()

    def stop(*_: Any) -> None:
        stopped.set()
        raise KeyboardInterrupt

    previous = signal.signal(signal.SIGINT, stop)
    status, summary = "incomplete", "The run was stopped before it finished."
    try:
        summary = lead(run_id, claim_count, stopped)
        status = "completed"
    except Exception as error:  # the run must be closed whatever went wrong
        summary = f"The run stopped early. {main.describe(error)}"
    finally:
        signal.signal(signal.SIGINT, previous)
        summary = f"{count_outcomes()}\n{summary}"
        if missed := missed_claims():
            status = "incomplete"
            summary = f"{summary}\nStill waiting: {', '.join(missed)}."
        print(finish_run(run_id, status, summary)["summary"])
