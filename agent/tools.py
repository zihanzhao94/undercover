"""The claim agent's tools, each named after the backend operation it calls."""

import json
from collections.abc import Callable
from typing import Any, Literal

from langchain_core.tools import tool

from agent import backend
from agent.backend import BackendError, call_backend


def reply(request: Callable[[], Any]) -> str:
    """Give the model the backend's answer, or its reason for refusing."""
    try:
        return json.dumps(request(), ensure_ascii=False, separators=(",", ":"))
    except BackendError as refusal:
        return f"Refused with status {refusal}"


@tool
def get_claim(claim_id: str) -> str:
    """Get one claim in full: the story, the items claimed and the documents."""
    return reply(lambda: backend.get_claim(claim_id))


@tool
def get_policy(policy_id: str) -> str:
    """Get a policy: the plan, add-ons, purchase date, trip and travelers."""
    return reply(lambda: call_backend("GET", f"/api/policies/{policy_id}"))


@tool
def get_claim_history(customer_id: str) -> str:
    """Get a customer's earlier claims, with the outcome and the amount paid."""
    return reply(lambda: call_backend("GET", f"/api/customers/{customer_id}/claims"))


@tool
def list_sections() -> str:
    """List the sections of the policy wording and the claims manual, with topics."""
    return reply(lambda: call_backend("GET", "/api/sections"))


@tool
def get_section(document: Literal["wording", "manual"], number: int) -> str:
    """Get one section of the policy wording or the claims manual in full."""
    return reply(lambda: call_backend("GET", f"/api/sections/{document}/{number}"))


@tool
def record_decision(
    claim_id: str,
    decision: Literal["approve", "decline", "refer"],
    payout: float,
    section: str,
    reason: str,
) -> str:
    """Record the decision on a claim; an approval over the limit waits for sign-off."""
    body = {
        "decision": decision,
        "payout": round(payout, 2),
        "section": section,
        "reason": reason,
    }
    return reply(lambda: backend.record_decision(claim_id, body))


@tool
def pay_claim(claim_id: str, amount: float) -> str:
    """Pay an approved claim its payout, unless it needs a handler's sign-off."""
    return reply(lambda: backend.pay_claim(claim_id, round(amount, 2)))


TOOLS = [
    get_claim,
    get_policy,
    get_claim_history,
    list_sections,
    get_section,
    record_decision,
    pay_claim,
]
