"""The backend's API: one function for each operation the agent uses."""

import os
import time
import uuid
from collections.abc import Callable
from typing import Any

import httpx

DEFAULT_URL = "http://localhost:8000"
RETRY_WAITS = (1, 2, 4)


class BackendError(Exception):
    """The backend refused a request."""


def connect() -> httpx.Client:
    """Return a client for the backend at UNDERCOVER_API, or on this machine."""
    return httpx.Client(base_url=os.getenv("UNDERCOVER_API", DEFAULT_URL), timeout=30)


def send(method: str, path: str, body: dict[str, Any] | None) -> Any:
    """Send one request and return its JSON, raising if it fails or is refused."""
    with connect() as client:
        response = client.request(method, path, json=body)
    if (
        response.is_server_error
        or response.status_code == httpx.codes.TOO_MANY_REQUESTS
    ):
        response.raise_for_status()
    if response.is_error:
        raise BackendError(f"{response.status_code}: {response.json()['detail']}")
    return response.json()


def request(
    method: str,
    path: str,
    body: dict[str, Any] | None = None,
    saved: Callable[[], Any] = lambda: None,
) -> Any:
    """Send a request, trying again after a timeout or a temporary error.

    A write can succeed although its answer is lost. `saved` looks for the result
    of an earlier try, and returns None if the write still has to be sent.
    """
    for wait in RETRY_WAITS:
        try:
            return send(method, path, body)
        except httpx.HTTPError:
            time.sleep(wait)
        if (found := saved()) is not None:
            return found
    return send(method, path, body)


def get_instructions() -> Any:
    """Return the instructions for running the queue and for working a claim."""
    return request("GET", "/api/instructions")


def list_claims() -> Any:
    """Return a line for every claim."""
    return request("GET", "/api/claims")


def get_claim(claim_id: str) -> Any:
    """Return a claim in full."""
    return request("GET", f"/api/claims/{claim_id}")


def get_policy(policy_id: str) -> Any:
    """Return a policy."""
    return request("GET", f"/api/policies/{policy_id}")


def get_claim_history(customer_id: str) -> Any:
    """Return a customer's earlier claims."""
    return request("GET", f"/api/customers/{customer_id}/claims")


def list_sections() -> Any:
    """Return the contents of the policy wording and the claims manual."""
    return request("GET", "/api/sections")


def get_section(document: str, number: int) -> Any:
    """Return one section of the wording or the manual."""
    return request("GET", f"/api/sections/{document}/{number}")


def start_claim(claim_id: str, thread_id: str, run_id: int | None) -> Any:
    """Start a claim on this thread, for a run or by name, and return the claim."""

    def saved() -> Any:
        claim = get_claim(claim_id)
        ours = claim["status"] == "in_progress" and claim["thread_id"] == thread_id
        return claim if ours else None

    body = {"thread_id": thread_id, "run_id": run_id}
    return request("POST", f"/api/claims/{claim_id}/start", body, saved)


def record_step(claim_id: str, kind: str, content: str) -> None:
    """Record one step, which the backend keeps once however often it's sent."""
    body = {"kind": kind, "content": content, "request_id": str(uuid.uuid4())}
    request("POST", f"/api/claims/{claim_id}/steps", body)


def fail_claim(claim_id: str, thread_id: str, reason: str) -> Any:
    """Record that this thread's try at a claim failed, and return the claim."""

    def saved() -> Any:
        claim = get_claim(claim_id)
        failed = claim["status"] != "in_progress" and claim["thread_id"] == thread_id
        return claim if failed else None

    return request("POST", f"/api/claims/{claim_id}/failure", {"reason": reason}, saved)


def record_decision(
    claim_id: str, decision: str, payout: float, section: str, reason: str
) -> Any:
    """Record the decision on a claim, and return the claim."""
    body = {
        "decision": decision,
        "payout": round(payout, 2),
        "section": section,
        "reason": reason,
    }

    def saved() -> Any:
        claim = get_claim(claim_id)
        recorded = claim["decision"]
        return claim if recorded and body.items() <= recorded.items() else None

    return request("POST", f"/api/claims/{claim_id}/decision", body, saved)


def pay_claim(claim_id: str, amount: float) -> Any:
    """Pay an approved claim, and return the payment."""
    body = {"amount": round(amount, 2)}

    def saved() -> Any:
        payment = get_claim(claim_id)["payment"]
        return payment if payment and body.items() <= payment.items() else None

    return request("POST", f"/api/claims/{claim_id}/payment", body, saved)


def recover_claims() -> None:
    """Put the claims that an interrupted run left in progress back in the queue."""
    request("POST", "/api/recovery")


def start_run(claim_cap: int | None) -> Any:
    """Start a run of the queue, and return the run."""
    return request("POST", "/api/runs", {"claim_cap": claim_cap})


def get_latest_run() -> Any:
    """Return the current run, or the last one."""
    return request("GET", "/api/runs/latest")


def save_todos(run_id: int, todos: list[Any]) -> Any:
    """Save a run's to-do list, and return the run."""
    return request("PUT", f"/api/runs/{run_id}/todos", {"todos": todos})


def list_missed_claims(run_id: int) -> Any:
    """Return the ids of the claims that a run should still work."""
    return request("GET", f"/api/runs/{run_id}/missed")


def finish_run(run_id: int, status: str, summary: str) -> Any:
    """Finish a run with its summary, and return the run."""

    def saved() -> Any:
        run = get_latest_run()
        return run if run["run_id"] == run_id and run["finished_at"] else None

    body = {"status": status, "summary": summary}
    return request("POST", f"/api/runs/{run_id}/finish", body, saved)
