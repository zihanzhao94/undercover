"""Requests to the UnderCover backend, tried again when they fail for a moment."""

import time
import uuid
from collections.abc import Callable
from typing import Any

import httpx

BACKEND_URL = "http://localhost:8000"
RETRY_WAITS = (1, 2, 4)


class BackendError(Exception):
    """The backend refused a request."""


def connect() -> httpx.Client:
    """Return a client for the UnderCover backend."""
    return httpx.Client(base_url=BACKEND_URL, timeout=30)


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


def call_backend(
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


def get_claim(claim_id: str) -> Any:
    """Return a claim in full."""
    return call_backend("GET", f"/api/claims/{claim_id}")


def start_claim(claim_id: str, thread_id: str, run_id: int | None) -> None:
    """Start a claim on this thread, for a run or by name."""

    def saved() -> Any:
        claim = get_claim(claim_id)
        ours = claim["status"] == "in_progress" and claim["thread_id"] == thread_id
        return claim if ours else None

    body = {"thread_id": thread_id, "run_id": run_id}
    call_backend("POST", f"/api/claims/{claim_id}/start", body, saved)


def record_step(claim_id: str, kind: str, content: str) -> None:
    """Record one step, which the backend keeps once however often it's sent."""
    body = {"kind": kind, "content": content, "request_id": str(uuid.uuid4())}
    call_backend("POST", f"/api/claims/{claim_id}/steps", body)


def fail_claim(claim_id: str, thread_id: str, reason: str) -> Any:
    """Record that this thread's try at a claim failed, and return the claim."""

    def saved() -> Any:
        claim = get_claim(claim_id)
        failed = claim["status"] != "in_progress" and claim["thread_id"] == thread_id
        return claim if failed else None

    return call_backend(
        "POST", f"/api/claims/{claim_id}/failure", {"reason": reason}, saved
    )


def record_decision(claim_id: str, body: dict[str, Any]) -> Any:
    """Record the decision on a claim, and return the claim."""

    def saved() -> Any:
        claim = get_claim(claim_id)
        decision = claim["decision"]
        return claim if decision and body.items() <= decision.items() else None

    return call_backend("POST", f"/api/claims/{claim_id}/decision", body, saved)


def pay_claim(claim_id: str, amount: float) -> Any:
    """Pay an approved claim, and return the payment."""

    def saved() -> Any:
        payment = get_claim(claim_id)["payment"]
        return payment if payment and payment["amount"] == amount else None

    return call_backend(
        "POST", f"/api/claims/{claim_id}/payment", {"amount": amount}, saved
    )


def finish_run(run_id: int, status: str, summary: str) -> Any:
    """Finish a run with its summary, and return the run."""

    def saved() -> Any:
        run = call_backend("GET", "/api/runs/latest")
        return run if run["run_id"] == run_id and run["finished_at"] else None

    body = {"status": status, "summary": summary}
    return call_backend("POST", f"/api/runs/{run_id}/finish", body, saved)
