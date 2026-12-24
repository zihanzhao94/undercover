"""The agent's work: one claim from start to finish, or a run of the whole queue."""

import signal
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from threading import Event
from typing import Any

from agent import api
from agent.harness import run_claim_agent, run_queue_agent
from agent.tools import ClaimContext, RunContext


def describe(error: Exception) -> str:
    """Put an error on one line of a readable length."""
    return " ".join(f"{type(error).__name__}: {error}".split())[:300]


def report(claim: Any, problem: str | None) -> str:
    """Say in one line how the work on a claim went."""
    claim_id, decision = claim["claim_id"], claim["decision"]
    if claim["status"] == "waiting":
        return f"{claim_id}  failed, back in the queue: {problem}"
    if claim["status"] == "left_for_handler":
        return f"{claim_id}  left for a handler: {problem}"
    if decision["decision"] != "approve":
        return f"{claim_id}  {decision['decision']}"
    paid = "paid" if claim["status"] == "decided" else "waiting for sign-off"
    return f"{claim_id}  approve  ${decision['payout']:,.2f}, {paid}"


def work_claim(claim_id: str, thread_id: str, run_id: int | None) -> str:
    """Have a new agent work one claim, and say in one line how it went."""
    claim = api.start_claim(claim_id, thread_id, run_id)
    problem = None
    try:
        run_claim_agent(
            ClaimContext(claim_id, claim["policy_id"], claim["customer_id"])
        )
    except Exception as error:  # whatever went wrong, the claim mustn't get stuck
        problem = describe(error)

    claim = api.get_claim(claim_id)
    if claim["status"] == "in_progress":
        problem = problem or "The agent stopped without a decision"
        return report(api.fail_claim(claim_id, thread_id, problem), problem)
    if problem:
        api.record_step(claim_id, "error", problem)
    decision = claim["decision"]
    approved = claim["status"] == "decided" and decision["decision"] == "approve"
    if approved and claim["payment"] is None:
        api.pay_claim(claim_id, decision["payout"])
    return report(claim, problem)


def recover() -> None:
    """Put right what an interrupted run left: claims in progress, unpaid approvals."""
    api.recover_claims()
    for claim in api.list_claims():
        approved = claim["status"] == "decided" and claim["decision"] == "approve"
        if approved and not claim["paid"]:
            api.pay_claim(claim["claim_id"], claim["payout"])


def work_named_claim(claim_id: str) -> None:
    """Work the claim named, and again if it fails and the backend allows it."""
    recover()
    try:
        while True:
            print(work_claim(claim_id, str(uuid.uuid4()), None), flush=True)
            if api.get_claim(claim_id)["status"] != "waiting":
                return
    except KeyboardInterrupt:
        api.recover_claims()
        raise


@contextmanager
def stopped_by_ctrl_c() -> Iterator[Event]:
    """Give an event that Ctrl-C sets, so that a run starts no more claims."""
    stopped = Event()

    def stop(*_: Any) -> None:
        stopped.set()
        raise KeyboardInterrupt

    previous = signal.signal(signal.SIGINT, stop)
    try:
        yield stopped
    finally:
        signal.signal(signal.SIGINT, previous)


def lead_run(run_id: int, claim_count: int) -> tuple[str, str]:
    """Have the queue agent lead a run, and return the run's status and summary."""
    with stopped_by_ctrl_c() as stopped:

        def work(claim_id: str) -> str:
            if stopped.is_set():
                return f"{claim_id}  not worked: the run was stopped"
            line = work_claim(claim_id, str(uuid.uuid4()), run_id)
            print(line, flush=True)
            return line

        try:
            return "completed", run_queue_agent(RunContext(run_id, work), claim_count)
        except Exception as error:  # the run must be closed whatever went wrong
            return "incomplete", f"The run stopped early. {describe(error)}"


def work_queue(claim_cap: int | None) -> None:
    """Run the queue once, printing a line for each claim and then the summary."""
    recover()
    waiting = [c for c in api.list_claims() if c["status"] == "waiting"]
    if not waiting:
        print("No claims are waiting.")
        return
    run_id = api.start_run(claim_cap)["run_id"]
    status, summary = "incomplete", "The run was stopped before it finished."
    try:
        status, summary = lead_run(run_id, len(waiting[:claim_cap]))
    finally:
        print(api.finish_run(run_id, status, summary)["summary"])
